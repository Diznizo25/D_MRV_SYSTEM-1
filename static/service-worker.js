/**
 * DMRV PWA Service Worker
 * Provides offline functionality, caching, and background sync
 */

const CACHE_NAME = 'dmrv-v1.0.0';
const RUNTIME_CACHE = 'dmrv-runtime-v1';

// Critical files to cache for offline use
const STATIC_ASSETS = [
  '/static/ngo_portal.html',
  '/static/login.html',
  '/static/signup.html',
  '/static/styles.css',
  '/static/script.js',
  '/static/manifest.json',
  '/static/icons/icon-192x192.png',
  '/static/icons/icon-512x512.png',
  // Leaflet CSS and JS will be cached on first use
];

// Install event - cache critical assets
self.addEventListener('install', (event) => {
  console.log('[Service Worker] Installing service worker...', CACHE_NAME);
  
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => {
        console.log('[Service Worker] Caching static assets');
        return cache.addAll(STATIC_ASSETS.map(url => new Request(url, {cache: 'reload'})));
      })
      .then(() => {
        console.log('[Service Worker] Installation complete');
        return self.skipWaiting(); // Activate immediately
      })
      .catch((error) => {
        console.error('[Service Worker] Installation failed:', error);
      })
  );
});

// Activate event - clean up old caches
self.addEventListener('activate', (event) => {
  console.log('[Service Worker] Activating service worker...');
  
  event.waitUntil(
    caches.keys()
      .then((cacheNames) => {
        return Promise.all(
          cacheNames.map((cacheName) => {
            if (cacheName !== CACHE_NAME && cacheName !== RUNTIME_CACHE) {
              console.log('[Service Worker] Deleting old cache:', cacheName);
              return caches.delete(cacheName);
            }
          })
        );
      })
      .then(() => {
        console.log('[Service Worker] Activation complete');
        return self.clients.claim(); // Take control immediately
      })
  );
});

// Fetch event - serve from cache, fallback to network
self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  
  // Skip cross-origin requests (e.g., Sentinel Hub API, Open-Meteo)
  if (url.origin !== location.origin) {
    return; // Let browser handle it normally
  }
  
  // Skip API endpoints - never cache these
  if (url.pathname.startsWith('/api/') || 
      url.pathname.startsWith('/submit-proof') ||
      url.pathname.startsWith('/validator/') ||
      url.pathname.startsWith('/admin/')) {
    return; // Always go to network for API calls
  }
  
  // For static assets: Cache-first strategy
  event.respondWith(
    caches.match(request)
      .then((cachedResponse) => {
        if (cachedResponse) {
          console.log('[Service Worker] Cache HIT:', url.pathname);
          return cachedResponse;
        }
        
        // Not in cache - fetch from network and cache for future
        console.log('[Service Worker] Cache MISS:', url.pathname);
        return fetch(request)
          .then((networkResponse) => {
            // Only cache successful responses
            if (networkResponse && networkResponse.status === 200) {
              const responseToCache = networkResponse.clone();
              caches.open(RUNTIME_CACHE)
                .then((cache) => {
                  cache.put(request, responseToCache);
                });
            }
            return networkResponse;
          })
          .catch((error) => {
            console.error('[Service Worker] Fetch failed:', url.pathname, error);
            
            // Return offline fallback page if available
            if (request.destination === 'document') {
              return caches.match('/static/ngo_portal.html');
            }
            
            throw error;
          });
      })
  );
});

// Background Sync - sync submissions when connection is restored
self.addEventListener('sync', (event) => {
  console.log('[Service Worker] Sync event triggered:', event.tag);
  
  if (event.tag === 'sync-submissions') {
    event.waitUntil(syncPendingSubmissions());
  }
});

/**
 * Sync pending submissions from IndexedDB to server
 */
async function syncPendingSubmissions() {
  try {
    console.log('[Service Worker] Starting submission sync...');
    
    // Open IndexedDB
    const db = await openSubmissionsDB();
    const tx = db.transaction(['pending_submissions'], 'readonly');
    const store = tx.objectStore('pending_submissions');
    const submissions = await getAllFromStore(store);
    
    console.log(`[Service Worker] Found ${submissions.length} pending submissions`);
    
    // Send each submission
    for (const submission of submissions) {
      try {
        await sendSubmission(submission);
        
        // Delete from IndexedDB after successful send
        const deleteTx = db.transaction(['pending_submissions'], 'readwrite');
        const deleteStore = deleteTx.objectStore('pending_submissions');
        await deleteStore.delete(submission.id);
        
        console.log(`[Service Worker] Synced submission ${submission.id}`);
      } catch (error) {
        console.error(`[Service Worker] Failed to sync submission ${submission.id}:`, error);
      }
    }
    
    console.log('[Service Worker] Sync complete');
  } catch (error) {
    console.error('[Service Worker] Sync failed:', error);
    throw error;
  }
}

/**
 * Open IndexedDB for submissions
 */
function openSubmissionsDB() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open('DMRVSubmissions', 1);
    
    request.onerror = () => reject(request.error);
    request.onsuccess = () => resolve(request.result);
    
    request.onupgradeneeded = (event) => {
      const db = event.target.result;
      if (!db.objectStoreNames.contains('pending_submissions')) {
        db.createObjectStore('pending_submissions', { keyPath: 'id', autoIncrement: true });
      }
    };
  });
}

/**
 * Get all items from an object store
 */
function getAllFromStore(store) {
  return new Promise((resolve, reject) => {
    const request = store.getAll();
    request.onerror = () => reject(request.error);
    request.onsuccess = () => resolve(request.result);
  });
}

/**
 * Send a submission to the server
 */
async function sendSubmission(submission) {
  const formData = new FormData();
  formData.append('farmer_id', submission.farmer_id);
  formData.append('latitude', submission.latitude);
  formData.append('longitude', submission.longitude);
  formData.append('submitted_lat', submission.submitted_lat);
  formData.append('submitted_lon', submission.submitted_lon);
  formData.append('nonce', submission.nonce);
  
  if (submission.area_hectares) {
    formData.append('area_hectares', submission.area_hectares);
  }
  if (submission.area_bbox) {
    formData.append('area_bbox', submission.area_bbox);
  }
  
  // Convert base64 video back to Blob
  const videoBlob = await fetch(submission.video_data).then(r => r.blob());
  formData.append('file', videoBlob, `proof_${Date.now()}.webm`);
  
  const response = await fetch('/submit-proof-async', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${submission.token}`
    },
    body: formData
  });
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: ${await response.text()}`);
  }
  
  return response.json();
}

// Message handler for communication with main thread
self.addEventListener('message', (event) => {
  console.log('[Service Worker] Message received:', event.data);
  
  if (event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
  
  if (event.data.type === 'CACHE_URLS') {
    event.waitUntil(
      caches.open(RUNTIME_CACHE)
        .then((cache) => cache.addAll(event.data.urls))
    );
  }
});

console.log('[Service Worker] Script loaded and ready');
