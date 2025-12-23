import os
import time
import json
from fastapi.testclient import TestClient
from pathlib import Path
import sys
PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import database.db as db
import requests

# environment toggles
os.environ['REAL_NDVI'] = '0'
os.environ['REAL_SOIL'] = '1'
os.environ['REAL_AUTH'] = '1'

# use project DB so frontend will see rows later
DB_PATH = os.path.join(PROJECT_ROOT, 'submissions.db')
db.DB_PATH = DB_PATH
db.init_db()

# import the app after env vars
from app import app, JOBS

# Mock Open-Meteo response
class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.headers = {'Content-Type': 'application/json'}
    def json(self):
        return self._payload
    def raise_for_status(self):
        if not (200 <= self.status_code < 300):
            raise requests.HTTPError(f"Status {self.status_code}")


def mock_get(url, *args, **kwargs):
    if 'open-meteo' in url:
        # create 14 hours spanning two dates to ensure before/after
        times = []
        vals = []
        for i in range(14):
            times.append(f"2025-10-10T{i:02d}:00:00Z")
            vals.append(0.12 + i * 0.01)
        return FakeResponse({'hourly': {'time': times, 'soil_moisture_0_7cm': vals}})
    return FakeResponse({}, status_code=404)

# apply monkeypatch
requests.get = mock_get

client = TestClient(app)

# prepare dummy file
file_bytes = b"dummyvideocontents"
files = {'file': ('dummy.mp4', file_bytes, 'video/mp4')}
data = {'farmer_id': 'Abdul25', 'nonce': 'n1', 'latitude': '1.23', 'longitude': '36.8'}

resp = client.post('/submit-proof-async', data=data, files=files)
print('submit status', resp.status_code, resp.text)
if resp.status_code not in (200, 202):
    raise SystemExit(1)
job_id = resp.json().get('job_id')
print('job_id', job_id)

# poll until done
end = time.time() + 15
while time.time() < end:
    r = client.get(f'/job/{job_id}')
    j = r.json()
    print('status', j.get('status'))
    if j.get('status') == 'done':
        print('result', json.dumps(j.get('result'), indent=2))
        break
    time.sleep(0.5)

# show DB rows for Abdul25
subs = db.get_submissions_by_farmer('Abdul25')
print('db rows count', len(subs))
for s in subs:
    print(json.dumps(s, default=str, indent=2))

print('\nDone')
