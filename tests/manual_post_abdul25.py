import time
import requests

SERVER = 'http://127.0.0.1:8000'

# prepare dummy file bytes
file_bytes = b"dummy-video-content"
files = {'file': ('dummy.mp4', file_bytes, 'video/mp4')}
# form data
data = {
    'farmer_id': 'Abdul25',
    'nonce': 'test-nonce',
    'client_timestamp': '',
    'latitude': '1.23',
    'longitude': '36.8'
}

print('Submitting dummy proof for Abdul25...')
resp = requests.post(SERVER + '/submit-proof-async', data=data, files=files)
print('submit status', resp.status_code)
if resp.status_code not in (200,202):
    print('submit failed', resp.text)
    raise SystemExit(1)
job_id = resp.json().get('job_id')
print('job_id', job_id)

# poll
end = time.time() + 20
while time.time() < end:
    r = requests.get(SERVER + f'/job/{job_id}')
    if r.status_code == 200:
        j = r.json()
        print('job status', j.get('status'))
        if j.get('status') == 'done':
            print('result:', j.get('result'))
            break
    time.sleep(0.5)

# fetch debug endpoints
print('\nFetching debug endpoints...')
print('submissions_count:', requests.get(SERVER + '/debug/submissions_count/Abdul25').text)
print('last_submission:', requests.get(SERVER + '/debug/last_submission/Abdul25').text)
print('api v2:', requests.get(SERVER + '/api/v2/farmer_submissions/Abdul25').text)
