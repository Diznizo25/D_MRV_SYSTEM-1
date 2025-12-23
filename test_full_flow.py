import requests
import time
import os

lat, lon = 0.352158, 37.572155
farmer_id = "Abdul25"

# small dummy file to upload; create if not present
dummy = 'dummy.mp4'
if not os.path.exists(dummy):
    with open(dummy, 'wb') as f:
        f.write(b'\x00\x00\x00')

files = {
    'file': (dummy, open(dummy, 'rb'), 'video/mp4')
}
data = {
    'farmer_id': farmer_id,
    'latitude': str(lat),
    'longitude': str(lon),
}

# submit to the real upload endpoint
submit_url = 'http://127.0.0.1:8000/submit-proof-async'
print('Submitting to', submit_url)
resp = requests.post(submit_url, data=data, files=files)
print('submit status', resp.status_code)
job_id = None
try:
    job_id = resp.json().get('job_id')
except Exception:
    print('Response:', resp.text)

if not job_id:
    print('Failed to obtain job_id from submission')
else:
    print('Submitted job:', job_id)
    # poll until done
    status = None
    for i in range(20):
        time.sleep(2)
        try:
            r = requests.get(f'http://127.0.0.1:8000/job/{job_id}')
            if r.status_code == 200:
                j = r.json()
                status = j.get('status')
                print('poll', i, 'status', status)
                if status == 'done':
                    print('Result:', j.get('result'))
                    break
            else:
                print('job query failed', r.status_code)
        except Exception as e:
            print('poll error', e)
