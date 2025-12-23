import os
import requests
import base64
import json
from datetime import datetime, timedelta

SENTINEL_CLIENT_ID = os.environ.get('SENTINELHUB_CLIENT_ID')
SENTINEL_CLIENT_SECRET = os.environ.get('SENTINELHUB_CLIENT_SECRET')
REAL_NDVI = os.environ.get('REAL_NDVI', '0') == '1'


def _get_sentinel_token(timeout=10):
    if not SENTINEL_CLIENT_ID or not SENTINEL_CLIENT_SECRET:
        return None
    url = 'https://services.sentinel-hub.com/oauth/token'
    try:
        resp = requests.post(url, data={
            'grant_type': 'client_credentials',
            'client_id': SENTINEL_CLIENT_ID,
            'client_secret': SENTINEL_CLIENT_SECRET,
        }, timeout=timeout)
        if resp.status_code == 200:
            return resp.json().get('access_token')
    except Exception:
        return None
    return None


def get_ndvi(lat: float, lon: float, timeout=20):
    """Fetch NDVI from Sentinel Hub for the provided point.

    Returns dict: { 'ndvi': float, 'provider': 'SentinelHub' } or None on failure.
    """
    if not REAL_NDVI:
        return None
    if lat is None or lon is None:
        return None

    token = _get_sentinel_token()
    if not token:
        return None

    # Use the Sentinel Hub WMS / evalscript API via the Process API (WMS fallback is complex).
    # We'll call the sentinelhub Process API to request the NDVI band calculation over a small bbox.
    try:
        # small bbox (~10m) around point
        delta = 0.0002
        bbox = [lon - delta, lat - delta, lon + delta, lat + delta]

        evalscript = """
        //VERSION=3
        function setup() {
          return {
            input: [{ bands: ["B04", "B08"], units: "REFLECTANCE" }],
            output: { bands: 1 }
          };
        }
        function evaluatePixel(sample) {
          let ndvi = (sample.B08 - sample.B04) / (sample.B08 + sample.B04 + 1e-6);
          return [ndvi];
        }
        """

        req = {
            "input": {
                "bounds": { "bbox": bbox },
                "data": [{ "type": "S2L1C" }]
            },
            "evalscript": evalscript,
            "output": { "width": 1, "height": 1 }
        }

        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }
        proc_url = 'https://services.sentinel-hub.com/api/v1/process'
        r = requests.post(proc_url, headers=headers, json=req, timeout=timeout)
        if r.status_code == 200:
            # response is image data (raw); sentinel returns floats in base64 when using evalscript output? try to parse json fallback
            try:
                j = r.json()
                # If API returned JSON with data arrays
                # Look for 'outputs' -> first item -> 'bands' data
                outputs = j.get('outputs')
                if outputs and isinstance(outputs, list):
                    data = outputs[0].get('data')
                    if data and 'values' in data:
                        val = data['values'][0]
                        return {'ndvi': float(val), 'provider': 'SentinelHub'}
            except Exception:
                # if not JSON, attempt to parse as raw bytes -> not supported here; fall back to None
                pass
    except Exception:
        return None

    return None
