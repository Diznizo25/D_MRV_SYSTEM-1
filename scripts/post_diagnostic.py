import requests
import time
import os
import traceback

BASE = os.environ.get('DMRV_BASE', 'http://127.0.0.1:8000')
FARMER = 'test_farmer_diag'

print('Posting a single diagnostic submission to', BASE)
filename = 'diag_payload.txt'
with open(filename, 'wb') as f:
    f.write(b'diagnostic')

files = {'file': (filename, open(filename, 'rb'), 'text/plain')}
data = {'farmer_id': FARMER, 'latitude': '0.35', 'longitude': '37.57'}

try:
    start = time.time()
    r = requests.post(f"{BASE}/submit-proof/", data=data, files=files, timeout=60)
    duration = time.time() - start
    print('POST status', r.status_code, 'duration', duration)
    try:
        print('POST json:', r.json())
    except Exception:
        print('POST text:', r.text[:1000])
except Exception as e:
    print('POST failed:')
    traceback.print_exc()

# health
print('\nFetching /health')
try:
    h = requests.get(f"{BASE}/health", timeout=20)
    print('health status', h.status_code)
    print(h.json())
except Exception:
    traceback.print_exc()

# progress
print('\nFetching /api/farmer_progress/{FARMER}')
try:
    p = requests.get(f"{BASE}/api/farmer_progress/{FARMER}", timeout=30)
    print('progress status', p.status_code)
    try:
        print(p.json())
    except Exception:
        print('progress text:', p.text[:1000])
except Exception:
    traceback.print_exc()

try:
    os.remove(filename)
except:
    pass

print('\nDiagnostic complete')
