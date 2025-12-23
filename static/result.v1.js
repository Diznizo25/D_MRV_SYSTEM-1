console.log('result.v1.js loaded');

window.addEventListener('DOMContentLoaded', () => {
  const $ = id => document.getElementById(id);
  const params = new URLSearchParams(window.location.search);
  const prefilled = params.get('farmer');
  const API_BASE = window.location.origin;
  const chartCanvas = $('trend-chart');
  let chart = null;

  $('farmer_id_input').value = prefilled || '';

  async function loadHistory(farmer) {
    if (!farmer) return;
    try {
  const res = await fetch(`${API_BASE}/api/v2/farmer_submissions/${encodeURIComponent(farmer)}`);
      if (!res.ok) throw new Error('fetch failed');
      const j = await res.json();
      renderHistory(j.submissions || []);
    } catch (e) { console.error(e); alert('Unable to load history'); }
  }

  function renderHistory(subs) {
    const list = $('history-list'); list.innerHTML = '';
    // sort ascending by timestamp
    subs.sort((a,b)=> new Date(a.timestamp) - new Date(b.timestamp));
    const labels = subs.map(s => new Date(s.timestamp).toLocaleString());
    const ndvi = subs.map(s => s.ndvi || 0);
    const soil = subs.map(s => s.soil_regen_score || 0);

    subs.forEach(s => {
      const el = document.createElement('div'); el.className = 'submission-row card small';
      el.innerHTML = `<div><strong>${new Date(s.timestamp).toLocaleString()}</strong></div>
                      <div>NDVI: ${s.ndvi ?? '-'} | Soil: ${s.soil_regen_score ?? '-'} | Stage: ${s.stage || '-'}</div>
                      <div class="muted">Proof: ${s.proof_hash || '-'}</div>`;
      el.addEventListener('click', () => {
        if (s.file_url) window.open(s.file_url, '_blank');
      });
      list.appendChild(el);
    });

    // draw chart
    if (chart) chart.destroy();
    chart = new Chart(chartCanvas.getContext('2d'), {
      type: 'line',
      data: {
        labels,
        datasets: [
          { label: 'NDVI', data: ndvi, borderColor: '#2b9348', backgroundColor: 'rgba(43,147,72,0.12)', tension: 0.2 },
          { label: 'Soil regen score', data: soil, borderColor: '#ffb703', backgroundColor: 'rgba(255,183,3,0.12)', tension: 0.2, yAxisID: 'y2' }
        ]
      },
      options: {
        scales: {
          y: { beginAtZero: true, suggestedMax: 1 },
          y2: { position: 'right', beginAtZero: true, suggestedMax: 1 }
        }
      }
    });
  }

  $('load_btn').addEventListener('click', () => loadHistory($('farmer_id_input').value.trim()));

  if (prefilled) loadHistory(prefilled);
});