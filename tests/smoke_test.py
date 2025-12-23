import os
import time
import json
from fastapi.testclient import TestClient
from pathlib import Path

# ensure project root is on sys.path so imports work when running this script directly
import sys
PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import database.db as db
import requests

# Ensure env toggles are set before importing the app
import os
os.environ['REAL_NDVI'] = '1'
os.environ['REAL_SOIL'] = '1'
os.environ['REAL_AUTH'] = '1'
os.environ['SENTINELHUB_CLIENT_ID'] = 'fake-client'
os.environ['SENTINELHUB_CLIENT_SECRET'] = 'fake-secret'

# The app import must happen after env vars
from app import app, JOBS

# ---- Helpers to mock requests ----
class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
    def json(self):
        return self._payload
    def raise_for_status(self):
        if not (200 <= self.status_code < 300):
            raise requests.HTTPError(f"Status {self.status_code}")


def mock_post(url, *args, **kwargs):
    # sentinel token endpoint
    if 'oauth' in url or 'token' in url:
        return FakeResponse({'access_token': 'fake-token'})
    # sentinel process endpoint
    if 'process' in url:
        # return a JSON shape with outputs.stats.mean
        return FakeResponse({'outputs': [{'stats': {'mean': 0.42}}]})
    return FakeResponse({}, status_code=404)


def mock_get(url, *args, **kwargs):
    if 'open-meteo' in url:
        # return simple hourly soil array with 48 points (24 before, 24 after)
        times = []
        vals = []
        for i in range(48):
            times.append(f"2025-10-19T{i:02d}:00:00Z")
            vals.append(0.1 + (i * 0.001))
        return FakeResponse({'hourly': {'time': times, 'soil_moisture_0_7cm': vals}})
    return FakeResponse({}, status_code=404)


def run_smoke_submission():
    import tempfile
    # Use a temporary DB path for isolation
    tmpdir = tempfile.mkdtemp()
    test_db = os.path.join(tmpdir, 'submissions_test.db')
    db.DB_PATH = str(test_db)
    db.init_db()

    # Monkeypatch network calls to be offline-safe
    requests.post = mock_post
    requests.get = mock_get

    client = TestClient(app)

    # prepare a tiny dummy file
    file_bytes = b"\x00\x00\x00dummyvideo"
    files = {'file': ('dummy.mp4', file_bytes, 'video/mp4')}
    data = {'farmer_id': 'smoke_farmer', 'nonce': 'n1', 'latitude': '1.23', 'longitude': '36.8'}

    # submit
    resp = client.post('/submit-proof-async', data=data, files=files)
    if resp.status_code not in (200, 202):
        print('[TEST] submit failed', resp.status_code, resp.text)
        return 1
    j = resp.json()
    job_id = j.get('job_id')
    if not job_id:
        print('[TEST] no job id returned', j)
        return 1
    print('\n[TEST] Submitted job_id=', job_id)

    # poll job until done (timeout 15s)
    end = time.time() + 15
    job = None
    while time.time() < end:
        r = client.get(f'/job/{job_id}')
        if r.status_code != 200:
            print('[TEST] job lookup failed', r.status_code, r.text)
            return 1
        job = r.json()
        print('[TEST] job status=', job.get('status'))
        if job.get('status') == 'done':
            break
        time.sleep(0.5)

    if not job or job.get('status') != 'done':
        print('Job did not finish in time:', job)
        return 1

    result = job.get('result') or job
    print('[TEST] job result =', json.dumps(result, indent=2))

    # verify fields
    if 'ndvi' not in result or 'soil_regen_score' not in result or 'stage' not in result:
        print('[TEST] Missing required fields in result')
        return 1

    # ensure NDVI is not null when REAL_NDVI is enabled
    if os.environ.get('REAL_NDVI') == '1' and result.get('ndvi') is None:
        print('[TEST] NDVI is null despite REAL_NDVI=1')
        return 1

    # check DB
    subs = db.get_submissions_by_farmer('smoke_farmer')
    print('[TEST] DB submissions count =', len(subs))
    if len(subs) < 1:
        print('[TEST] no db rows')
        return 1
    row = subs[-1]
    print('[TEST] DB last row =', json.dumps(row, indent=2))
    if row['farmer_id'] != 'smoke_farmer':
        print('[TEST] farmer_id mismatch', row['farmer_id'])
        return 1

    # Print a clear formatted summary
    print('\n=== SMOKE TEST SUMMARY ===')
    print('job_id:', job_id)
    print('status:', job.get('status'))
    print('ndvi:', result.get('ndvi'))
    print('soil_regen_score:', result.get('soil_regen_score'))
    print('stage:', result.get('stage'))
    print('db_rows:', len(subs))
    return 0


if __name__ == '__main__':
    exit(run_smoke_submission())