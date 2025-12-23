/**
 * IndexedDB Utility for Offline Submission Storage
 * Stores submissions when offline and syncs when connection is restored
 */

const DB_NAME = 'DMRVSubmissions';
const DB_VERSION = 1;
const STORE_NAME = 'pending_submissions';

/**
 * Open IndexedDB database
 */
function openDB() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    
    request.onerror = () => {
      console.error('[IndexedDB] Failed to open database:', request.error);
      reject(request.error);
    };
    
    request.onsuccess = () => {
      console.log('[IndexedDB] Database opened successfully');
      resolve(request.result);
    };
    
    request.onupgradeneeded = (event) => {
      console.log('[IndexedDB] Upgrading database schema...');
      const db = event.target.result;
      
      // Create object store for pending submissions
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        const store = db.createObjectStore(STORE_NAME, { keyPath: 'id', autoIncrement: true });
        store.createIndex('timestamp', 'timestamp', { unique: false });
        store.createIndex('farmer_id', 'farmer_id', { unique: false });
        console.log('[IndexedDB] Created pending_submissions store');
      }
    };
  });
}

/**
 * Store submission offline for later sync
 */
async function storeSubmissionOffline(submissionData) {
  try {
    const db = await openDB();
    const tx = db.transaction([STORE_NAME], 'readwrite');
    const store = tx.objectStore(STORE_NAME);
    
    const submission = {
      ...submissionData,
      timestamp: new Date().toISOString(),
      synced: false
    };
    
    return new Promise((resolve, reject) => {
      const request = store.add(submission);
      
      request.onerror = () => {
        console.error('[IndexedDB] Failed to store submission:', request.error);
        reject(request.error);
      };
      
      request.onsuccess = () => {
        const id = request.result;
        console.log(`[IndexedDB] Stored submission offline with ID: ${id}`);
        resolve(id);
      };
    });
  } catch (error) {
    console.error('[IndexedDB] storeSubmissionOffline error:', error);
    throw error;
  }
}

/**
 * Get all pending submissions
 */
async function getPendingSubmissions() {
  try {
    const db = await openDB();
    const tx = db.transaction([STORE_NAME], 'readonly');
    const store = tx.objectStore(STORE_NAME);
    
    return new Promise((resolve, reject) => {
      const request = store.getAll();
      
      request.onerror = () => {
        console.error('[IndexedDB] Failed to get submissions:', request.error);
        reject(request.error);
      };
      
      request.onsuccess = () => {
        console.log(`[IndexedDB] Retrieved ${request.result.length} pending submissions`);
        resolve(request.result);
      };
    });
  } catch (error) {
    console.error('[IndexedDB] getPendingSubmissions error:', error);
    throw error;
  }
}

/**
 * Delete a submission after successful sync
 */
async function deleteSubmission(id) {
  try {
    const db = await openDB();
    const tx = db.transaction([STORE_NAME], 'readwrite');
    const store = tx.objectStore(STORE_NAME);
    
    return new Promise((resolve, reject) => {
      const request = store.delete(id);
      
      request.onerror = () => {
        console.error('[IndexedDB] Failed to delete submission:', request.error);
        reject(request.error);
      };
      
      request.onsuccess = () => {
        console.log(`[IndexedDB] Deleted submission ${id}`);
        resolve();
      };
    });
  } catch (error) {
    console.error('[IndexedDB] deleteSubmission error:', error);
    throw error;
  }
}

/**
 * Sync all pending submissions to server
 */
async function syncPendingSubmissions() {
  try {
    console.log('[Sync] Starting sync of pending submissions...');
    
    const submissions = await getPendingSubmissions();
    
    if (submissions.length === 0) {
      console.log('[Sync] No pending submissions to sync');
      return { synced: 0, failed: 0 };
    }
    
    let synced = 0;
    let failed = 0;
    
    for (const submission of submissions) {
      try {
        await syncSingleSubmission(submission);
        await deleteSubmission(submission.id);
        synced++;
        console.log(`[Sync] Successfully synced submission ${submission.id}`);
      } catch (error) {
        failed++;
        console.error(`[Sync] Failed to sync submission ${submission.id}:`, error);
      }
    }
    
    console.log(`[Sync] Complete: ${synced} synced, ${failed} failed`);
    return { synced, failed };
  } catch (error) {
    console.error('[Sync] syncPendingSubmissions error:', error);
    throw error;
  }
}

/**
 * Sync a single submission to the server
 */
async function syncSingleSubmission(submission) {
  const formData = new FormData();
  formData.append('farmer_id', submission.farmer_id);
  formData.append('latitude', submission.latitude);
  formData.append('longitude', submission.longitude);
  formData.append('submitted_lat', submission.submitted_lat || submission.latitude);
  formData.append('submitted_lon', submission.submitted_lon || submission.longitude);
  formData.append('nonce', submission.nonce);
  
  if (submission.area_hectares) {
    formData.append('area_hectares', submission.area_hectares);
  }
  if (submission.area_bbox) {
    formData.append('area_bbox', submission.area_bbox);
  }
  
  // Convert base64 video data back to Blob
  const videoBlob = await fetch(submission.video_data).then(r => r.blob());
  formData.append('file', videoBlob, `proof_${Date.now()}.webm`);
  
  const headers = {};
  if (submission.token) {
    headers['Authorization'] = `Bearer ${submission.token}`;
  }
  
  const response = await fetch('/submit-proof-async', {
    method: 'POST',
    headers: headers,
    body: formData
  });
  
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`HTTP ${response.status}: ${errorText}`);
  }
  
  return response.json();
}

/**
 * Check if online
 */
function isOnline() {
  return navigator.onLine;
}

/**
 * Register sync when connection is restored
 */
function registerBackgroundSync() {
  if ('serviceWorker' in navigator && 'sync' in ServiceWorkerRegistration.prototype) {
    navigator.serviceWorker.ready.then((registration) => {
      return registration.sync.register('sync-submissions');
    }).then(() => {
      console.log('[Sync] Background sync registered');
    }).catch((error) => {
      console.error('[Sync] Background sync registration failed:', error);
    });
  }
}

// Auto-sync when connection is restored
window.addEventListener('online', () => {
  console.log('[Network] Connection restored, attempting sync...');
  syncPendingSubmissions().catch(error => {
    console.error('[Network] Auto-sync failed:', error);
  });
});

// Export functions for use in other scripts
window.OfflineStorage = {
  storeSubmissionOffline,
  getPendingSubmissions,
  deleteSubmission,
  syncPendingSubmissions,
  isOnline,
  registerBackgroundSync
};
