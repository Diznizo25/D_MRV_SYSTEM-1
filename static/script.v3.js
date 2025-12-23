// Clean frontend script for DMRV demo (v3)
console.log('DMRV script v3 loaded');
window.addEventListener('DOMContentLoaded', () => {
  const API_BASE = (window.location.origin && (window.location.hostname === '127.0.0.1' || window.location.hostname === 'localhost')) ? window.location.origin : window.location.origin;

  const $ = id => document.getElementById(id);
  const elements = {
    farmerId: $('farmer_id'), genNonceBtn: $('gen-nonce'), nonceBox: $('nonce-box'),
    startRec: $('start-rec'), stopRec: $('stop-rec'), reRecord: $('re-record'),
    preview: $('preview'), playback: $('playback'), submitBtn: $('submit-btn'),
    status: $('status'), autoGeo: $('auto_geo'), cameraSelect: $('camera-select'),
    toggleCameraBtn: $('toggle-camera'), submissionsList: $('submissions-list'),
    ndviChartCanvas: $('ndvi-chart'), overlay: $('overlay'), deviceSig: $('device_sig'),
    clientTs: $('client_ts'), latitude: $('latitude'), longitude: $('longitude'),
    modal: $('modal'), modalVideo: $('modal-video'), modalTitle: $('modal-title')
  };

  let mediaRecorder = null;
  let recordedBlobs = [];
  let stream = null;
  let deviceList = [];
  let currentDeviceId = null;
  let lastNonce = null;
  let ndviChart = null;

  const setStatus = (t) => { if (elements.status) elements.status.textContent = t; };
  const showOverlay = (on) => { if (elements.overlay) elements.overlay.style.display = on ? 'flex' : 'none'; };
  const genNonce = () => (crypto?.randomUUID ? crypto.randomUUID() : ('n-' + Math.random().toString(36).slice(2,10)));
  const nowISO = () => new Date().toISOString();

  async function computeDeviceSignature() {
    try {
      const enc = new TextEncoder();
      const data = navigator.userAgent + '|' + nowISO();
      const hash = await crypto.subtle.digest('SHA-256', enc.encode(data));
      return Array.from(new Uint8Array(hash)).map(b => b.toString(16).padStart(2, '0')).join('');
    } catch (e) {
      return 'unknown';
    }
  }

  async function listVideoDevices() {
    if (!navigator.mediaDevices?.enumerateDevices) return;
    try {
      const devs = await navigator.mediaDevices.enumerateDevices();
      deviceList = devs.filter(d => d.kind === 'videoinput');
      if (!elements.cameraSelect) return;
      elements.cameraSelect.innerHTML = '';
      if (deviceList.length === 0) { elements.cameraSelect.style.display = 'none'; return; }
      elements.cameraSelect.style.display = 'inline-block';
      deviceList.forEach((d, i) => {
        const o = document.createElement('option');
        o.value = d.deviceId; o.text = d.label || `Camera ${i+1}`; elements.cameraSelect.appendChild(o);
      });
      const back = deviceList.find(d => /back|rear|environment/i.test(d.label));
      currentDeviceId = back ? back.deviceId : deviceList[0].deviceId;
      elements.cameraSelect.value = currentDeviceId;
    } catch (e) {
      console.warn('listVideoDevices', e);
    }
  }

  async function startCamera(deviceId = null, preferEnv = true) {
    if (!navigator.mediaDevices?.getUserMedia) { setStatus('No camera API'); return; }
    if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null; }
    const constraints = { audio: true, video: {} };
    if (deviceId) constraints.video.deviceId = { exact: deviceId };
    else constraints.video.facingMode = { ideal: preferEnv ? 'environment' : 'user' };
    try {
      stream = await navigator.mediaDevices.getUserMedia(constraints);
    } catch (e) {
      try { stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: true }); } catch (err) { alert('Camera access required'); setStatus('No camera'); return; }
    }
    if (elements.preview) { elements.preview.srcObject = stream; elements.preview.play().catch(() => {}); }
    await listVideoDevices();
    if (elements.submitBtn) elements.submitBtn.disabled = false;
    setStatus('Camera ready');
  }

  async function switchCamera() {
    if (deviceList.length > 1) {
      const idx = deviceList.findIndex(d => d.deviceId === currentDeviceId);
      const next = deviceList[(idx + 1) % deviceList.length];
      currentDeviceId = next.deviceId; elements.cameraSelect.value = currentDeviceId; await startCamera(currentDeviceId, false); return;
    }
    await startCamera(null, true);
  }

  function startRecording() {
    if (!stream) { alert('No camera stream'); return; }
    recordedBlobs = [];
    try { mediaRecorder = new MediaRecorder(stream, { mimeType: 'video/webm;codecs=vp8,opus' }); } catch (e) { try { mediaRecorder = new MediaRecorder(stream); } catch (err) { alert('Recording not supported'); return; } }
    mediaRecorder.ondataavailable = e => { if (e.data && e.data.size > 0) recordedBlobs.push(e.data); };
    mediaRecorder.onstop = () => {
      const blob = new Blob(recordedBlobs, { type: 'video/webm' });
      if (elements.playback) { elements.playback.src = URL.createObjectURL(blob); elements.playback.style.display = 'block'; }
      if (elements.preview) elements.preview.style.display = 'none';
      if (elements.reRecord) elements.reRecord.disabled = false;
      if (elements.stopRec) elements.stopRec.disabled = true;
      if (elements.startRec) elements.startRec.disabled = false;
      setStatus('Recording stopped');
    };
    mediaRecorder.start();
    if (elements.stopRec) elements.stopRec.disabled = false; if (elements.startRec) elements.startRec.disabled = true; if (elements.reRecord) elements.reRecord.disabled = true;
    setStatus('Recording…');
    setTimeout(() => { if (mediaRecorder && mediaRecorder.state === 'recording') mediaRecorder.stop(); }, 30000);
  }

  function stopRecording() { if (mediaRecorder && mediaRecorder.state === 'recording') mediaRecorder.stop(); }
  function getRecordedFile() { if (!recordedBlobs?.length) return null; const blob = new Blob(recordedBlobs, { type: 'video/webm' }); return new File([blob], `recording_${Date.now()}.webm`, { type: 'video/webm' }); }

  async function submitAsync() {
    const farmer = elements.farmerId?.value?.trim(); if (!farmer) { alert('Please enter Farmer ID'); return; }
    const file = getRecordedFile(); if (!file) { alert('No recording'); return; }
    if (!lastNonce) { lastNonce = genNonce(); if (elements.nonceBox) elements.nonceBox.textContent = lastNonce; }
    const devSig = await computeDeviceSignature(); const clientTs = nowISO();
    let lat = null, lon = null;
    if (elements.autoGeo?.checked) {
      try { const pos = await new Promise((res, rej) => navigator.geolocation.getCurrentPosition(res, rej, { enableHighAccuracy: true, timeout: 10000 })); lat = pos.coords.latitude; lon = pos.coords.longitude; if (elements.latitude) elements.latitude.value = lat.toFixed(6); if (elements.longitude) elements.longitude.value = lon.toFixed(6); } catch (e) { console.warn('geo', e); }
    }
    const fd = new FormData(); fd.append('farmer_id', farmer); fd.append('file', file); fd.append('nonce', lastNonce); fd.append('device_signature', devSig); fd.append('client_timestamp', clientTs); if (lat) fd.append('latitude', lat); if (lon) fd.append('longitude', lon);

    showOverlay(true); setStatus('Uploading...');
    try {
      const res = await fetch(`${API_BASE}/submit-proof-async`, { method: 'POST', body: fd });
      if (!res.ok) throw new Error(await res.text());
      const j = await res.json(); setStatus(`Job accepted ${j.job_id}`);
        const job = await pollJob(j.job_id);
        showOverlay(false);
        
        // If workflow is enabled and pending validation, don't redirect
        if (job.status === 'workflow_pending') {
          setStatus('✅ Submitted successfully - awaiting approval');
          // Clear form
          if (elements.farmerId) elements.farmerId.value = '';
          recordedBlobs = [];
          return;
        }
        
        // redirect to farmer result page which shows history and trend
        window.location.href = `${API_BASE}/static/result.html?farmer=${encodeURIComponent(farmer)}`;
    } catch (e) { showOverlay(false); setStatus('Upload failed'); console.error(e); alert(e.message || e); }
  }

  async function pollJob(jobId, timeout = 120000) {
    const start = Date.now(); while (Date.now() - start < timeout) {
      try { 
        const r = await fetch(`${API_BASE}/job/${jobId}`); 
        const j = await r.json(); 
        
        // Handle workflow mode (pending validation)
        if (j.workflow_enabled && j.workflow_status === 'pending_validation') {
          setStatus('✅ Submitted - Awaiting Validator Approval');
          showOverlay(false);
          alert('Submission successful!\n\nYour proof is now awaiting validator approval.\n\nStatus: ' + j.workflow_status + '\n\nMessage: ' + (j.message || 'Use the validator portal to approve this submission.'));
          return { status: 'workflow_pending', job_id: jobId, message: j.message };
        }
        
        if (j.status === 'done') return j.result || j; 
        if (j.status === 'error') throw new Error(j.error || 'job error'); 
        setStatus(`Job: ${j.status}`); 
      } catch (e) { console.warn('poll', e); }
      await new Promise(r => setTimeout(r, 3000));
    }
    throw new Error('poll timeout');
  }

  function renderJobResult(job) { const r = job.result || job; setStatus('Analysis complete'); alert(`NDVI: ${r.ndvi}
Soil: ${r.soil_regen_score ?? r.soil_regeneration?.soil_regen_score}
Auth: ${r.authenticity}
Stage: ${r.stage}`); }

  async function loadSubmissions(farmer) { if (!farmer) return; try { const r = await fetch(`${API_BASE}/api/farmer_submissions/${encodeURIComponent(farmer)}`); const j = await r.json(); if (j.submissions) renderSubmissions(j.submissions); } catch (e) { console.warn('loadSubmissions', e); } }

  function renderSubmissions(subs) {
    if (!elements.submissionsList) return; elements.submissionsList.innerHTML = '';
    subs.forEach(s => {
      const row = document.createElement('div'); row.className = 'submission-row card small';
      row.innerHTML = `<div><strong>${new Date(s.timestamp).toLocaleString()}</strong> — NDVI ${s.ndvi}</div><div>${s.stage || 'pending'}</div><div class="muted">Nonce: ${s.proof_hash || '-'}</div>`;
      row.addEventListener('click', () => { if (s.file_url) { if (elements.modalVideo) elements.modalVideo.src = s.file_url; if (elements.modal) elements.modal.style.display = 'block'; if (elements.modalTitle) elements.modalTitle.textContent = `Submission ${s.id || ''}`; } });
      elements.submissionsList.appendChild(row);
    });
  }

  // UI wiring (safe guards)
  elements.genNonceBtn?.addEventListener('click', () => { lastNonce = genNonce(); if (elements.nonceBox) elements.nonceBox.textContent = lastNonce; });
  elements.startRec?.addEventListener('click', async () => { if (!stream) { setStatus('Initializing camera...'); try { await listVideoDevices(); await startCamera(currentDeviceId, true); } catch (e) { console.warn('camera init failed', e); setStatus('Camera init failed'); alert('Unable to access camera. Please allow camera permission.'); return; } } startRecording(); });
  elements.stopRec?.addEventListener('click', stopRecording);
  elements.reRecord?.addEventListener('click', () => { recordedBlobs = []; if (elements.playback) elements.playback.style.display = 'none'; if (elements.preview) elements.preview.style.display = 'block'; if (elements.reRecord) elements.reRecord.disabled = true; if (elements.submitBtn) elements.submitBtn.disabled = true; });
  elements.submitBtn?.addEventListener('click', submitAsync);
  elements.toggleCameraBtn?.addEventListener('click', switchCamera);
  elements.cameraSelect?.addEventListener('change', async (e) => { currentDeviceId = e.target.value; await startCamera(currentDeviceId, false); });
  document.getElementById('modal-close')?.addEventListener('click', () => { if (elements.modal) elements.modal.style.display = 'none'; if (elements.modalVideo) { elements.modalVideo.pause(); elements.modalVideo.src = ''; } });

  // startup
  (async () => {
    try { const sig = await computeDeviceSignature(); if (elements.deviceSig) elements.deviceSig.textContent = sig.slice(0, 12); if (elements.clientTs) elements.clientTs.value = nowISO(); } catch (e) { console.warn('computeDeviceSignature failed', e); }
    // do not auto-start camera on load for privacy; wait for user press
  })();

});
