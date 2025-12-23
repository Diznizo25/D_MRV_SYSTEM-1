from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks, Request, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
import uuid
import shutil
import os
import asyncio
from datetime import datetime, timedelta
import logging
import requests
import json
from database import db
import io
from typing import Optional
from jose import jwt

# Import auth utilities and schemas
from validators.auth_real import (
    get_current_user, 
    require_role, 
    require_roles, 
    TokenData,
    SECRET_KEY,
    ALGORITHM
)
from schemas import (
    SubmissionStatus, 
    ValidationRequest, 
    TokenResponse, 
    LoginRequest,
    UserRegistration,
    UserResponse
)
import bcrypt

# Import report generator
from report_generator import generate_html_report

# Password hashing functions using bcrypt directly
def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against a bcrypt hash"""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

# Feature toggles from environment
REAL_NDVI = os.environ.get('REAL_NDVI', '0') == '1'
REAL_SOIL = os.environ.get('REAL_SOIL', '0') == '1'
REAL_AUTH = os.environ.get('REAL_AUTH', '0') == '1'

# Sentinel credentials from environment
SENTINEL_CLIENT_ID = os.environ.get('SENTINELHUB_CLIENT_ID')
SENTINEL_CLIENT_SECRET = os.environ.get('SENTINELHUB_CLIENT_SECRET')
try:
    import numpy as np
except Exception:
    np = None
try:
    import tifffile
except Exception:
    tifffile = None
try:
    from sentinelhub import SHConfig, BBox, CRS, MimeType, SentinelHubStatistical, SentinelHubRequest
    SDK_AVAILABLE = True
except Exception:
    SDK_AVAILABLE = False

# --- logging
logger = logging.getLogger('dmrv')
logging.basicConfig(level=logging.INFO)

# --- app
app = FastAPI(title='DMRV Production-lite')
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

ROOT = os.path.dirname(__file__)
UPLOAD_DIR = os.path.join(ROOT, 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)

app.mount('/static', StaticFiles(directory=os.path.join(ROOT, 'static')), name='static')
# Note: /uploads is now protected by a separate endpoint below (see /protected/uploads/{filename})
# Commenting out public upload access to enforce role-based access control
# app.mount('/uploads', StaticFiles(directory=UPLOAD_DIR), name='uploads')

# no-cache for static during development
@app.middleware('http')
async def no_cache_static(request: Request, call_next):
    response = await call_next(request)
    try:
        if request.url.path.startswith('/static/'):
            response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    except Exception:
        pass
    return response

# in-memory job store
JOBS = {}

# init DB
@app.on_event('startup')
def startup_event():
    db.init_db()


def get_ndvi_for_point(lat: float, lon: float, when_iso: str = None, area_bbox=None):
    """
    Fetch mean NDVI using Sentinel Hub Statistics API, with robust GeoTIFF fallback.
    
    Args:
        lat: Center latitude (fallback if area_bbox not provided)
        lon: Center longitude (fallback if area_bbox not provided)
        when_iso: Timestamp (optional)
        area_bbox: Optional list [minLon, minLat, maxLon, maxLat] for area-based analysis

    Returns normalized NDVI in [0,1]. Always returns a float (0.0 fallback).
    """
    # quick guards
    if not REAL_NDVI:
        logger.info('REAL_NDVI disabled; skipping NDVI')
        return 0.0
    if not SENTINEL_CLIENT_ID or not SENTINEL_CLIENT_SECRET:
        logger.warning('Sentinel credentials not configured; returning 0.0')
        return 0.0

    # Use provided bounding box or create small bbox around point
    if area_bbox and isinstance(area_bbox, (list, tuple)) and len(area_bbox) == 4:
        bbox = area_bbox
        logger.info(f'[NDVI] Using area-based analysis: bbox={bbox}')
    else:
        # Fallback to single-point analysis
        delta = 0.0005
        bbox = [lon - delta, lat - delta, lon + delta, lat + delta]
        logger.info(f'[NDVI] Using point-based analysis: lat={lat}, lon={lon}')

    # time window
    now = datetime.utcnow()
    start = (now - timedelta(days=7)).strftime('%Y-%m-%dT00:00:00Z')
    end = now.strftime('%Y-%m-%dT00:00:00Z')

    evalscript = "//VERSION=3\nfunction setup(){return{input:[\"B04\",\"B08\"],output:{bands:1,sampleType:\"FLOAT32\"}}}\nfunction evaluatePixel(s){return [(s.B08 - s.B04)/(s.B08 + s.B04 + 1e-6)];}"

    # get token
    token = _sentinel_token()
    if not token:
        logger.warning('Failed to get sentinel token; returning 0.0')
        return 0.0

    headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}

    # 1) Try Statistics API
    stats_url = 'https://services.sentinel-hub.com/api/v1/statistics'
    stats_payload = {
        'input': {'bounds': {'bbox': bbox}, 'data': [{'type': 'sentinel-2-l2a'}]},
        'aggregation': {'timeRange': {'from': start, 'to': end}, 'evalscript': evalscript, 'aggregationInterval': {'of': 'P1D'}},
        'output': {'statistics': {'default': {}}}
    }

    try:
        logger.info(f"[NDVI] bbox={bbox} calling statistics API from={start} to={end}")
        r = requests.post(stats_url, json=stats_payload, headers=headers, timeout=60)
        if r.status_code == 200:
            j = r.json()
            # try to find a numeric mean
            def walk_find_mean(o):
                if isinstance(o, dict):
                    for k, v in o.items():
                        if isinstance(v, (int, float)):
                            return float(v)
                        res = walk_find_mean(v)
                        if res is not None:
                            return res
                elif isinstance(o, list):
                    for item in o:
                        res = walk_find_mean(item)
                        if res is not None:
                            return res
                return None

            mean_val = walk_find_mean(j)
            if mean_val is not None:
                nd = max(-1.0, min(1.0, float(mean_val)))
                nd_norm = (nd + 1.0) / 2.0
                logger.info(f"[NDVI] statistics mean={nd:.4f} normalized={nd_norm:.4f}")
                return max(0.0, min(1.0, nd_norm))
        else:
            # log error and proceed to Process API fallbacks
            try:
                logger.warning(f"Sentinel Statistics API error status={r.status_code} body={r.text[:500]}")
            except Exception:
                logger.warning('Sentinel Statistics API error status=%s', getattr(r, 'status_code', None))
    except Exception as e:
        logger.warning('Sentinel Statistics request failed: %s', e)

    # 2) Try Process API JSON output (small 1x1) for quick numeric
    proc_url = 'https://services.sentinel-hub.com/api/v1/process'
    proc_json_payload = {'input': stats_payload['input'], 'evalscript': evalscript, 'output': {'width': 1, 'height': 1}}
    try:
        logger.info('[NDVI] calling Process API (JSON/1x1) as fallback')
        r2 = requests.post(proc_url, json=proc_json_payload, headers=headers, timeout=60)
        if r2.status_code == 200:
            # Attempt to parse json
            try:
                jr = r2.json()
                def walk_find_float(o):
                    if isinstance(o, dict):
                        for k, v in o.items():
                            if isinstance(v, (int, float)):
                                return float(v)
                            res = walk_find_float(v)
                            if res is not None:
                                return res
                    elif isinstance(o, list):
                        for item in o:
                            res = walk_find_float(item)
                            if res is not None:
                                return res
                    return None
                val = walk_find_float(jr)
                if val is not None:
                    nd = max(-1.0, min(1.0, float(val)))
                    nd_norm = (nd + 1.0) / 2.0
                    logger.info(f"[NDVI] Process API JSON mean={nd:.4f} normalized={nd_norm:.4f}")
                    return max(0.0, min(1.0, nd_norm))
            except Exception:
                pass
        else:
            try:
                logger.warning(f"Sentinel Process API JSON error status={r2.status_code} body={r2.text[:500]}")
            except Exception:
                logger.warning('Sentinel Process API JSON error status=%s', getattr(r2, 'status_code', None))
    except Exception as e:
        logger.warning('Sentinel Process API JSON request failed: %s', e)

    # 3) TIFF fallback: request image/tiff and compute mean NDVI locally
    try:
        if tifffile is None or np is None:
            logger.warning('tifffile or numpy not available for TIFF fallback; returning 0.0')
            return 0.0

        tiff_payload = {'input': stats_payload['input'], 'evalscript': evalscript, 'output': {'responses': [{'identifier': 'default', 'format': {'type': 'image/tiff'}}]}}
        logger.info('[NDVI] requesting GeoTIFF from Process API as final fallback')
        rt = requests.post(proc_url, json=tiff_payload, headers=headers, timeout=90)
        if rt.status_code != 200:
            try:
                logger.warning(f"Sentinel TIFF request non-200 status={rt.status_code} body={rt.text[:500]}")
            except Exception:
                logger.warning('Sentinel TIFF request non-200 status=%s', getattr(rt, 'status_code', None))
            return 0.0

        content = rt.content
        try:
            bio = io.BytesIO(content)
            arr = tifffile.imread(bio)
        except Exception as e:
            logger.warning('Failed to parse TIFF content: %s', e)
            return 0.0

        try:
            a = np.array(arr, dtype=float)
            # reduce to a single band array
            if a.ndim == 3 and a.shape[0] == 1:
                a = a[0]
            if a.ndim == 3 and a.shape[2] == 1:
                a = a[:, :, 0]
            # compute mean ignoring NaNs
            mean_ndvi = float(np.nanmean(a))
            mean_ndvi = max(-1.0, min(1.0, mean_ndvi))
            mean_norm = (mean_ndvi + 1.0) / 2.0
            mean_norm = max(0.0, min(1.0, mean_norm))
            logger.info(f"[NDVI] mean={mean_ndvi:.4f} (from GeoTIFF fallback) normalized={mean_norm:.4f}")
            return mean_norm
        except Exception as e:
            logger.warning('Failed to compute NDVI from TIFF: %s', e)
            return 0.0
    except Exception as e:
        logger.warning('TIFF fallback failed: %s', e)
        return 0.0


def get_ndvi_with_sdk(lat: float, lon: float, area_bbox=None):
    """
    Use sentinelhub SDK to request statistics (mean NDVI) for a small bbox and 7-day window.
    
    Args:
        lat: Center latitude (fallback if area_bbox not provided)
        lon: Center longitude (fallback if area_bbox not provided)
        area_bbox: Optional list [minLon, minLat, maxLon, maxLat] for area-based analysis
    """
    if not SDK_AVAILABLE:
        logger.info('sentinelhub SDK not available')
        return None
    token = None
    try:
        token = _sentinel_token()
    except Exception:
        token = None
    if not token:
        logger.warning('Sentinel credentials not configured; skipping SDK NDVI')
        return None

    config = SHConfig()
    # SHConfig will pick credentials from env vars if present
    try:
        # Use provided bounding box or create small bbox around point
        if area_bbox and isinstance(area_bbox, (list, tuple)) and len(area_bbox) == 4:
            minLon, minLat, maxLon, maxLat = area_bbox
            bbox = BBox(bbox=[minLon, minLat, maxLon, maxLat], crs=CRS.WGS84)
            logger.info(f'Using area-based NDVI analysis: bbox={area_bbox}')
        else:
            # Fallback to single-point analysis
            delta = 0.0005
            bbox = BBox(bbox=[lon - delta, lat - delta, lon + delta, lat + delta], crs=CRS.WGS84)
            logger.info(f'Using point-based NDVI analysis: lat={lat}, lon={lon}')
        
        now = datetime.utcnow()
        start = now - timedelta(days=7)
        end = now

        evalscript_ndvi = """
//VERSION=3
function setup() {
  return {
    input: ["B04", "B08"],
    output: [{ id: "NDVI", bands: 1 }]
  };
}
function evaluatePixel(sample) {
  let ndvi = (sample.B08 - sample.B04) / (sample.B08 + sample.B04 + 1e-6);
  return [ndvi];
}
"""

        request = SentinelHubStatistical(
            data_collection='S2L2A',
            geometry=bbox.geometry,
            time_range=(start, end),
            evalscript=evalscript_ndvi,
            config=config
        )
        stats = request.get_data()
        # stats is typically a list with statistics content
        if not stats:
            return None
        # try to locate NDVI mean
        try:
            # stats[0]['outputs']['NDVI']['statistics']['mean'] or similar
            s0 = stats[0]
            # deep walk
            def walk_find(o):
                if isinstance(o, dict):
                    for k, v in o.items():
                        if k.lower() == 'mean' and isinstance(v, (int, float)):
                            return float(v)
                        res = walk_find(v)
                        if res is not None:
                            return res
                elif isinstance(o, list):
                    for item in o:
                        res = walk_find(item)
                        if res is not None:
                            return res
                return None
            val = walk_find(s0)
            if val is not None:
                nd = float(val)
                nd = max(-1.0, min(1.0, nd))
                nd_norm = (nd + 1.0) / 2.0
                nd_norm = max(0.0, min(1.0, nd_norm))
                logger.info('SDK NDVI raw=%s normalized=%s', nd, nd_norm)
                return nd_norm
        except Exception as e:
            logger.warning('SDK statistics parse failed: %s', e)
    except Exception as e:
        logger.warning('sentinelhub SDK request failed: %s', e)
    return None


def _sentinel_token(timeout=10):
    """Obtain Sentinel Hub OAuth token using client credentials."""
    if not SENTINEL_CLIENT_ID or not SENTINEL_CLIENT_SECRET:
        return None
    try:
        resp = requests.post('https://services.sentinel-hub.com/oauth/token', data={
            'grant_type': 'client_credentials',
            'client_id': SENTINEL_CLIENT_ID,
            'client_secret': SENTINEL_CLIENT_SECRET,
        }, timeout=timeout)
        resp.raise_for_status()
        return resp.json().get('access_token')
    except Exception as e:
        try:
            logger.warning('Sentinel token fetch failed: %s body=%s', getattr(e, 'response', None) and getattr(e.response, 'text', None), getattr(e, 'response', None) and getattr(e.response, 'status_code', None))
        except Exception:
            pass
        return None


# --------------------------
# Open-Meteo helper
# --------------------------

def get_soil_moisture(lat: float, lon: float):
    if not REAL_SOIL:
        logger.info('REAL_SOIL disabled; skipping soil')
        return None

    vars_to_try = ['soil_moisture_0_1cm', 'soil_moisture_1_3cm', 'soil_moisture_0_7cm']

    # request 7-day window by default
    today = datetime.utcnow().date()
    start_date = (today - timedelta(days=7)).isoformat()
    end_date = today.isoformat()

    base = 'https://archive-api.open-meteo.com/v1/era5'

    def compute_before_after(daily_map):
        dates = sorted(daily_map.keys())
        if not dates:
            return None, None
        # average first 3 days and last 3 days (or fewer if not present)
        first_days = dates[:3]
        last_days = dates[-3:]
        def avg_days(day_list):
            vals = []
            for d in day_list:
                vals.extend(daily_map.get(d, []))
            if not vals:
                return None
            return sum(vals) / len(vals)
        return avg_days(first_days), avg_days(last_days)

    # Try each variable individually (7-day window, then 3-day fallback)
    from collections import defaultdict
    for var in vars_to_try:
        params = f'?latitude={lat}&longitude={lon}&start_date={start_date}&end_date={end_date}&hourly={var}&timezone=UTC'
        url = base + params
        try:
            r = requests.get(url, timeout=20)
            if r.status_code >= 400:
                logger.warning(f'Open-Meteo archive error status={r.status_code} body={r.text[:300]} for url={url}')
                # try smaller window (3 days)
                sd = (today - timedelta(days=3)).isoformat()
                params2 = f'?latitude={lat}&longitude={lon}&start_date={sd}&end_date={end_date}&hourly={var}&timezone=UTC'
                r2 = requests.get(base + params2, timeout=20)
                r2.raise_for_status()
                j = r2.json()
            else:
                r.raise_for_status()
                j = r.json()
        except Exception as e:
            logger.warning('Open-Meteo request failed for var=%s: %s', var, e)
            continue

        hourly = j.get('hourly', {})
        arr = hourly.get(var) or []
        times = hourly.get('time') or []
        if not arr or not times:
            logger.info('Open-Meteo var=%s returned no hourly data; trying next', var)
            continue

        daily = defaultdict(list)
        for t, v in zip(times, arr):
            d = t.split('T')[0]
            try:
                daily[d].append(float(v))
            except Exception:
                pass

        before, after = compute_before_after(daily)
        if before is None or after is None:
            logger.info('Open-Meteo var=%s insufficient daily coverage; trying next', var)
            continue

        regen = after - before
        logger.info(f"[Soil] variable={var} before={before} after={after} regen={regen}")
        return {'soil_moisture_before': before, 'soil_moisture_after': after, 'variable': var, 'soil_regen_score': regen}

    # if all vars failed, return None
    logger.warning('Open-Meteo archive returned no usable soil variable for lat=%s lon=%s; trying forecast fallback', lat, lon)

    # fallback: try public forecast endpoint with past_days=7
    for var in vars_to_try:
        try:
            fut = f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly={var}&past_days=7&forecast_days=0&timezone=UTC'
            r = requests.get(fut, timeout=20)
            r.raise_for_status()
            j = r.json()
            hourly = j.get('hourly', {})
            arr = hourly.get(var) or []
            times = hourly.get('time') or []
            if not arr or not times:
                continue
            from collections import defaultdict
            daily = defaultdict(list)
            for t, v in zip(times, arr):
                d = t.split('T')[0]
                try:
                    daily[d].append(float(v))
                except Exception:
                    pass
            before, after = compute_before_after(daily)
            if before is None or after is None:
                continue
            regen = after - before
            logger.info(f"[Soil-Forecast] variable={var} before={before} after={after} regen={regen}")
            return {'soil_moisture_before': before, 'soil_moisture_after': after, 'variable': var, 'soil_regen_score': regen}
        except Exception as e:
            logger.warning('Open-Meteo forecast fallback failed for var=%s: %s', var, e)

    # Final fallback: return zeroed numeric result (so callers always get numbers)
    logger.warning('All Open-Meteo attempts failed; returning zeroed soil values for lat=%s lon=%s', lat, lon)
    return {'soil_moisture_before': 0.0, 'soil_moisture_after': 0.0, 'variable': None, 'soil_regen_score': 0.0}


# --------------------------
# Background processing
# --------------------------
async def process_submission_job(job_id, farmer_id, file_path, nonce, device_signature, client_timestamp, latitude, longitude):
    # mark processing
    JOBS[job_id]['status'] = 'processing'
    JOBS[job_id].setdefault('stages', []).append('ndvi')

    lat = float(latitude) if latitude not in (None, '', 'None') else None
    lon = float(longitude) if longitude not in (None, '', 'None') else None

    # fetch NDVI with one retry/fallback; ensure numeric
    ndvi_val = 0.0
    try:
        if lat is not None and lon is not None:
            ndvi_val = get_ndvi_for_point(lat, lon, None)
            logger.info(f"[Job {job_id}] NDVI raw: {ndvi_val}")
            if ndvi_val is None:
                logger.info(f"[Job {job_id}] NDVI returned None; retrying once")
                ndvi_val = get_ndvi_for_point(lat, lon, None)
                logger.info(f"[Job {job_id}] NDVI retry raw: {ndvi_val}")
            if ndvi_val is None:
                ndvi_val = 0.0
    except Exception as e:
        logger.warning('[Job %s] NDVI error: %s', job_id, e)
        ndvi_val = 0.0

    # fetch soil moisture
    soil_result = None
    try:
        if lat is not None and lon is not None:
            soil_result = get_soil_moisture(lat, lon)
            logger.info(f"[Job {job_id}] Soil result: {soil_result}")
    except Exception as e:
        logger.warning('[Job %s] Soil error: %s', job_id, e)
        soil_result = None

    # compute a simple soil regeneration score (after - before) if available
    soil_regen = None
    try:
        if soil_result and soil_result.get('soil_moisture_before') is not None and soil_result.get('soil_moisture_after') is not None:
            before = float(soil_result.get('soil_moisture_before'))
            after = float(soil_result.get('soil_moisture_after'))
            soil_regen = after - before
        # also accept soil_regen_score returned by soil helper
        if soil_regen is None and soil_result and soil_result.get('soil_regen_score') is not None:
            soil_regen = float(soil_result.get('soil_regen_score'))
    except Exception:
        soil_regen = None

    # authenticity placeholder
    authenticity = None
    if REAL_AUTH:
        # small placeholder - real implementation would call an ML model or API
        authenticity = 0.8

    # stage determination with historical NDVI check
    try:
        nd = float(ndvi_val)
        regen = float(soil_regen) if soil_regen is not None else 0.0
        # fetch last 3 ndvi values for farmer
        try:
            prev_ndvi = db.query_last_ndvi(farmer_id, limit=3)
        except Exception:
            prev_ndvi = []

        # Verified requires 3 prior NDVI measurements and all of them must be lower than current NDVI.
        # This prevents a single spike from marking a field as verified; it enforces sustained improvement.
        try:
            prev_ok = False
            if len(prev_ndvi) >= 3:
                prev_ok = all((float(x) < nd) for x in prev_ndvi)
        except Exception:
            prev_ok = False

        if len(prev_ndvi) >= 3 and nd > 0.6 and regen > 0.05 and prev_ok:
            stage = 'verified'
        elif nd > 0.5 and regen > 0.03:
            stage = 'early_regeneration'
        else:
            stage = 'baseline'
    except Exception:
        stage = 'baseline'

    # timestamp
    timestamp_iso = datetime.utcnow().isoformat() + 'Z'

    # save to DB
    try:
        safe_ndvi = float(ndvi_val) if ndvi_val is not None else 0.0
        safe_before = float(soil_result.get('soil_moisture_before')) if soil_result and soil_result.get('soil_moisture_before') is not None else 0.0
        safe_after = float(soil_result.get('soil_moisture_after')) if soil_result and soil_result.get('soil_moisture_after') is not None else 0.0
        safe_regen = float(soil_regen) if soil_regen is not None else 0.0
        db.save_submission({
            'job_id': job_id,
            'farmer_id': farmer_id,
            'timestamp': timestamp_iso,
            'latitude': lat,
            'longitude': lon,
            'ndvi': safe_ndvi,
            'soil_moisture_before': safe_before,
            'soil_moisture_after': safe_after,
            'soil_regen_score': safe_regen,
            'authenticity': authenticity,
            'stage': stage,
            'proof_hash': os.path.basename(file_path) if file_path else None,
            'file_path': file_path,
            'soil_variable': soil_result.get('variable') if soil_result else None,
        })
        logger.info(f"[Job {job_id}] Farmer={farmer_id}, NDVI={safe_ndvi:.3f}, Regen={safe_regen:.4f}, Stage={stage}")
        # Log soil variable used for traceability
        if soil_result and soil_result.get('variable'):
            logger.info(f"[Job {job_id}] Soil variable used: {soil_result.get('variable')}")
    except Exception as e:
        logger.warning(f"[Job {job_id}] DB save failed: {e}")

    # update job store with result
    JOBS[job_id]['status'] = 'done'
    JOBS[job_id]['result'] = {
        'job_id': job_id,
        'farmer_id': farmer_id,
        'timestamp': timestamp_iso,
        'ndvi': ndvi_val,
        'soil_regen_score': soil_regen,
        'stage': stage,
        'variable_used': soil_result.get('variable') if soil_result else None,
    }
    return JOBS[job_id]['result']


@app.get('/api/v2/farmer_submissions/{farmer_id}')
def farmer_submissions_v2(farmer_id: str):
    """Backward-compatible alias for older frontend versions that call /api/v2/..."""
    try:
        return farmer_submissions(farmer_id)
    except Exception:
        # return same shape as farmer_submissions would
        return {'farmer_id': farmer_id, 'submissions': []}


@app.get('/', response_class=HTMLResponse)
def index():
    """Redirect to login page for the 3-role portal system"""
    with open(os.path.join(ROOT, 'static', 'login.html'), 'r', encoding='utf-8') as f:
        return HTMLResponse(f.read())


# ============================================================================
# Authentication endpoints for 3-role workflow (ngo, validator, admin)
# ============================================================================

@app.post('/token', response_model=TokenResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    Login endpoint to obtain JWT token.
    Validates username and password against the users table in the database.
    """
    # Get user from database
    user = db.get_user_by_username(form_data.username)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if user is active
    if not user.get('is_active', 1):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is deactivated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Verify password
    if not verify_password(form_data.password, user['password_hash']):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Create JWT token
    access_token = jwt.encode(
        {"sub": user['username'], "role": user['role']},
        SECRET_KEY,
        algorithm=ALGORITHM
    )
    
    return {"access_token": access_token, "token_type": "bearer"}


@app.post('/register', response_model=UserResponse)
async def register(user_data: UserRegistration):
    """
    Register a new user account.
    Creates user with hashed password in the database.
    """
    # Validate role
    valid_roles = ['ngo', 'validator', 'admin']
    if user_data.role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Must be one of: {', '.join(valid_roles)}"
        )
    
    # Validate username length
    if len(user_data.username) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username must be at least 3 characters long"
        )
    
    # Validate password strength
    if len(user_data.password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters long"
        )
    
    # Hash password
    password_hash = hash_password(user_data.password)
    
    # Create user in database
    try:
        user_id = db.create_user(
            username=user_data.username,
            email=user_data.email,
            password_hash=password_hash,
            role=user_data.role,
            organization=user_data.organization
        )
        
        # Fetch created user
        user = db.get_user_by_username(user_data.username)
        
        logger.info(f"New user registered: {user_data.username} with role {user_data.role}")
        
        return UserResponse(
            id=user['id'],
            username=user['username'],
            email=user['email'],
            role=user['role'],
            organization=user['organization'],
            created_at=user['created_at'],
            is_active=bool(user['is_active'])
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create user account"
        )


# ============================================================================
# Modified submission endpoint with workflow status
# ============================================================================

@app.post('/submit-proof-async')
async def submit_proof_async(
    background_tasks: BackgroundTasks,
    farmer_id: str = Form(...),
    nonce: str = Form(None),
    device_signature: str = Form(None),
    client_timestamp: str = Form(None),
    latitude: str = Form(None),
    longitude: str = Form(None),
    submitted_lat: str = Form(None),  # GPS-detected coordinates (tamper-proof)
    submitted_lon: str = Form(None),  # GPS-detected coordinates (tamper-proof)
    area_hectares: str = Form(None),
    area_bbox: str = Form(None),
    file: UploadFile = File(...),
    current_user: Optional[TokenData] = Depends(get_current_user)
):
    """
    NGO submission endpoint - authentication optional for backward compatibility.
    Automatically sets status to 'pending_validation' and queues for validator review.
    
    NEW: GPS Validation - Compares submitted GPS coordinates with EXIF GPS from video.
    Rejects submission if distance > 30 meters to prevent location spoofing.
    
    TODO: Make authentication required once frontend is updated with login flow.
    """
    # If authenticated, check role is NGO
    if current_user and current_user.role != "ngo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only NGO users can submit proofs"
        )
    
    job_id = uuid.uuid4().hex
    filename = f"{job_id}_{file.filename}"
    path = os.path.join(UPLOAD_DIR, filename)
    
    # Save file
    with open(path, 'wb') as out:
        shutil.copyfileobj(file.file, out)

    JOBS[job_id] = {
        'job_id': job_id, 
        'status': 'queued', 
        'stages': ['received'],
        'workflow_status': SubmissionStatus.PENDING_VALIDATION  # New workflow status
    }
    
    # ============================================================================
    # GPS VALIDATION: Extract EXIF GPS from video and compare with submitted coords
    # ============================================================================
    from validators.exif_utils import extract_video_gps
    
    exif_lat = None
    exif_lon = None
    gps_distance = None
    gps_validation_passed = True
    gps_warning = None
    
    # Parse submitted coordinates (from GPS detection or manual entry)
    sub_lat = float(submitted_lat) if submitted_lat not in (None, '', 'None') else None
    sub_lon = float(submitted_lon) if submitted_lon not in (None, '', 'None') else None
    
    # Fallback to latitude/longitude if submitted_lat/lon not provided (backward compatibility)
    if sub_lat is None or sub_lon is None:
        sub_lat = float(latitude) if latitude not in (None, '', 'None') else None
        sub_lon = float(longitude) if longitude not in (None, '', 'None') else None
    
    if sub_lat is not None and sub_lon is not None:
        try:
            # Extract GPS from video EXIF metadata
            exif_data = extract_video_gps(path)
            exif_lat = exif_data.get('latitude')
            exif_lon = exif_data.get('longitude')
            
            if exif_lat and exif_lon:
                # Calculate distance between submitted and EXIF coordinates
                gps_distance = db.validate_gps_distance(sub_lat, sub_lon, exif_lat, exif_lon)
                logger.info(f"[Job {job_id}] GPS validation: submitted=({sub_lat},{sub_lon}), exif=({exif_lat},{exif_lon}), distance={gps_distance:.1f}m")
                
                # REJECT if distance > 30 meters (likely location spoofing)
                if gps_distance > 30:
                    logger.warning(f"[Job {job_id}] GPS VALIDATION FAILED: Distance {gps_distance:.1f}m exceeds 30m threshold")
                    # Clean up uploaded file
                    try:
                        os.remove(path)
                    except:
                        pass
                    
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"GPS mismatch: The recorded video location ({exif_lat:.6f}, {exif_lon:.6f}) is {gps_distance:.0f}m away from your detected location ({sub_lat:.6f}, {sub_lon:.6f}). Please ensure GPS tagging is enabled on your device and you're recording at the correct location."
                    )
                
                # ACCEPT with good validation
                logger.info(f"[Job {job_id}] GPS validation PASSED: distance {gps_distance:.1f}m within acceptable range")
                
            else:
                # EXIF GPS not found - log warning but continue (for browsers/devices without GPS tagging)
                logger.warning(f"[Job {job_id}] GPS validation SKIPPED: No EXIF GPS data found in video. This is expected for some browsers/devices.")
                gps_warning = "Video GPS metadata not available. Location validation bypassed."
                
        except HTTPException:
            # Re-raise validation failures
            raise
        except Exception as e:
            # Non-fatal EXIF extraction errors - log and continue
            logger.warning(f"[Job {job_id}] GPS extraction failed: {e}. Continuing without GPS validation.")
            gps_warning = f"GPS validation error: {str(e)}"
    else:
        logger.warning(f"[Job {job_id}] GPS validation SKIPPED: No submitted coordinates provided")
        gps_warning = "No GPS coordinates provided"
    
    # Save submission to DB immediately with pending_validation status
    try:
        submission_data = {
            'job_id': job_id,
            'farmer_id': farmer_id,
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'latitude': float(latitude) if latitude not in (None, '', 'None') else sub_lat,
            'longitude': float(longitude) if longitude not in (None, '', 'None') else sub_lon,
            'file_path': path,
            'proof_hash': os.path.basename(path),
            'status': SubmissionStatus.PENDING_VALIDATION,  # Set status to pending
            'stage': 'baseline',
            # GPS validation fields
            'submitted_lat': sub_lat,
            'submitted_lon': sub_lon,
            'exif_lat': exif_lat,
            'exif_lon': exif_lon,
            'gps_distance_meters': gps_distance,
        }
        
        # Add area-based analysis data if provided
        if area_bbox and area_bbox not in (None, '', 'None'):
            submission_data['area_bbox'] = area_bbox
        if area_hectares and area_hectares not in (None, '', 'None'):
            submission_data['area_hectares'] = float(area_hectares)
        
        db.save_submission(submission_data)
        logger.info(f"[Job {job_id}] Submission saved with status=pending_validation for farmer={farmer_id}")
        if area_bbox:
            logger.info(f"[Job {job_id}] Area-based analysis enabled: {area_hectares} ha, bbox={area_bbox}")
        if gps_distance is not None:
            logger.info(f"[Job {job_id}] GPS validation stored: distance={gps_distance:.1f}m")
    except Exception as e:
        logger.warning(f"[Job {job_id}] Initial DB save failed: {e}")
    
    logger.info(f"[Job {job_id}] queued for farmer={farmer_id}, awaiting validation")
    
    # BACKWARD COMPATIBILITY: If not authenticated (legacy frontend), auto-trigger analysis
    # This maintains the old behavior where analysis runs immediately
    # Set environment variable AUTO_ANALYZE=1 to enable this for legacy frontends
    auto_analyze = os.environ.get('AUTO_ANALYZE', '0') == '1'  # Default OFF for proper workflow
    
    if not current_user and auto_analyze:
        # Legacy mode: automatically run analysis without validation
        logger.info(f"[Job {job_id}] Auto-triggering analysis (backward compatibility mode)")
        
        # Get submission ID from database
        import sqlite3
        from database.db import DB_PATH
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute('SELECT id FROM submissions WHERE job_id = ?', (job_id,))
        row = cur.fetchone()
        conn.close()
        
        if row:
            submission_id = row[0]
            # Update status to sent_for_analysis
            db.update_submission_status(submission_id, SubmissionStatus.SENT_FOR_ANALYSIS)
            
            # Trigger analysis in background
            asyncio.create_task(
                run_analysis_for_submission(
                    submission_id,
                    job_id,
                    farmer_id,
                    path,
                    float(latitude) if latitude not in (None, '', 'None') else None,
                    float(longitude) if longitude not in (None, '', 'None') else None
                )
            )
            
            return JSONResponse({
                'job_id': job_id, 
                'status': 'processing',
                'message': 'Submission received, analysis in progress.'
            })
    
    # Return message indicating submission is awaiting validation
    return JSONResponse({
        'job_id': job_id, 
        'status': 'received',
        'message': 'Submission received, awaiting validation.'
    })


# ============================================================================
# Validator endpoints - require 'validator' or 'admin' role
# ============================================================================

@app.get('/validator/submissions')
async def get_pending_submissions(
    current_user: TokenData = Depends(require_roles(["validator", "admin"]))
):
    """
    List all submissions with status='pending_validation' for validators to review.
    Only accessible by validators and admins.
    """
    try:
        submissions = db.get_submissions_by_status(SubmissionStatus.PENDING_VALIDATION)
        
        # Format response with protected file URLs
        result = []
        for sub in submissions:
            result.append({
                'id': sub.get('id'),
                'job_id': sub.get('job_id'),
                'farmer_id': sub.get('farmer_id'),
                'timestamp': sub.get('timestamp'),
                'latitude': sub.get('latitude'),
                'longitude': sub.get('longitude'),
                'area_bbox': sub.get('area_bbox'),
                'area_hectares': sub.get('area_hectares'),
                'status': sub.get('status'),
                'file_url': f"/protected/uploads/{os.path.basename(sub.get('file_path', ''))}" if sub.get('file_path') else None,
                'proof_hash': sub.get('proof_hash'),
            })
        
        return {
            'count': len(result),
            'submissions': result
        }
    except Exception as e:
        logger.error(f"Error fetching pending submissions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch pending submissions"
        )


@app.get('/validator/validated_submissions')
async def get_validated_submissions(
    current_user: TokenData = Depends(require_roles(["validator", "admin"]))
):
    """
    List all submissions with status='validated' OR 'completed'.
    Shows both validated submissions ready for analysis and already analyzed ones.
    Only accessible by validators and admins.
    """
    try:
        # Get both validated and completed submissions
        validated_subs = db.get_submissions_by_status(SubmissionStatus.VALIDATED)
        completed_subs = db.get_submissions_by_status(SubmissionStatus.COMPLETED)
        
        # Combine both lists
        submissions = validated_subs + completed_subs
        
        # Format response with protected file URLs
        result = []
        for sub in submissions:
            result.append({
                'id': sub.get('id'),
                'job_id': sub.get('job_id'),
                'farmer_id': sub.get('farmer_id'),
                'timestamp': sub.get('timestamp'),
                'latitude': sub.get('latitude'),
                'longitude': sub.get('longitude'),
                'area_bbox': sub.get('area_bbox'),
                'area_hectares': sub.get('area_hectares'),
                'status': sub.get('status'),
                'file_url': f"/protected/uploads/{os.path.basename(sub.get('file_path', ''))}" if sub.get('file_path') else None,
                'proof_hash': sub.get('proof_hash'),
                'validator_id': sub.get('validator_id'),
                'validated_at': sub.get('validated_at'),
                'analysis_run_at': sub.get('analysis_run_at'),
                'ndvi_value': sub.get('ndvi'),
                'soil_moisture_before': sub.get('soil_moisture_before'),
                'soil_moisture_after': sub.get('soil_moisture_after'),
                'soil_regen_score': sub.get('soil_regen_score'),
                'soil_variable': sub.get('soil_variable'),
            })
        
        return {
            'count': len(result),
            'submissions': result
        }
    except Exception as e:
        logger.error(f"Error fetching validated submissions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch validated submissions"
        )


@app.post('/validator/validate/{submission_id}')
async def validate_submission(
    submission_id: int,
    validation: ValidationRequest,
    current_user: TokenData = Depends(require_roles(["validator", "admin"]))
):
    """
    Validator approves or rejects a submission.
    If approved, status is set to 'validated'.
    If rejected, status can be set to 'rejected' (optional enhancement).
    """
    try:
        # Check if submission exists
        submission = db.get_submission_by_id(submission_id)
        if not submission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Submission {submission_id} not found"
            )
        
        if validation.action == "approve":
            # Set status to validated
            db.update_submission_status(
                submission_id, 
                SubmissionStatus.VALIDATED, 
                validator_id=current_user.username
            )
            logger.info(f"[Validator {current_user.username}] Approved submission {submission_id}")
            return {
                'submission_id': submission_id,
                'status': SubmissionStatus.VALIDATED,
                'message': 'Submission validated successfully',
                'validator': current_user.username
            }
        elif validation.action == "reject":
            # Set status to rejected (you can add a 'rejected' status if needed)
            db.update_submission_status(
                submission_id, 
                'rejected', 
                validator_id=current_user.username
            )
            logger.info(f"[Validator {current_user.username}] Rejected submission {submission_id}")
            return {
                'submission_id': submission_id,
                'status': 'rejected',
                'message': 'Submission rejected',
                'validator': current_user.username
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid action. Use 'approve' or 'reject'"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error validating submission {submission_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to validate submission"
        )


@app.post('/validator/send_for_analysis/{submission_id}')
async def send_for_analysis(
    submission_id: int,
    background_tasks: BackgroundTasks,
    current_user: TokenData = Depends(require_roles(["validator", "admin"]))
):
    """
    Validator triggers NDVI/soil analysis for a validated submission.
    Reuses existing analysis function and sets status to 'sent_for_analysis'.
    Analysis runs in background and updates status to 'completed' when done.
    """
    try:
        # Check if submission exists and is validated
        submission = db.get_submission_by_id(submission_id)
        if not submission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Submission {submission_id} not found"
            )
        
        if submission.get('status') != SubmissionStatus.VALIDATED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Submission must be validated before analysis. Current status: {submission.get('status')}"
            )
        
        # Update status to sent_for_analysis
        db.update_submission_status(submission_id, SubmissionStatus.SENT_FOR_ANALYSIS)
        
        # Trigger background analysis using existing process_submission_job function
        job_id = submission.get('job_id')
        farmer_id = submission.get('farmer_id')
        file_path = submission.get('file_path')
        latitude = submission.get('latitude')
        longitude = submission.get('longitude')
        area_bbox = submission.get('area_bbox')
        area_hectares = submission.get('area_hectares')
        
        # Run analysis in background
        asyncio.create_task(
            run_analysis_for_submission(
                submission_id, 
                job_id, 
                farmer_id, 
                file_path, 
                latitude, 
                longitude,
                area_bbox=area_bbox,
                area_hectares=area_hectares
            )
        )
        
        logger.info(f"[Validator {current_user.username}] Sent submission {submission_id} for analysis")
        
        return {
            'submission_id': submission_id,
            'status': SubmissionStatus.SENT_FOR_ANALYSIS,
            'message': 'Submission sent for analysis',
            'job_id': job_id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending submission {submission_id} for analysis: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send submission for analysis"
        )


@app.get('/validator/generate_report/{submission_id}')
async def generate_report(
    submission_id: int,
    current_user: TokenData = Depends(require_roles(["validator", "admin"]))
):
    """
    Generate a professional HTML regeneration analysis report for a completed submission.
    The report includes NDVI, soil moisture data, confidence scores, and data provenance.
    Returns HTML that can be printed to PDF.
    """
    try:
        # Get submission details
        submission = db.get_submission_by_id(submission_id)
        if not submission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Submission {submission_id} not found"
            )
        
        # Check if submission has been analyzed
        if submission.get('status') != SubmissionStatus.COMPLETED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Report can only be generated for completed submissions. Current status: {submission.get('status')}"
            )
        
        # Get previous NDVI for comparison (if available)
        ndvi_previous = None
        try:
            prev_submissions = db.query_last_ndvi(submission.get('farmer_id'), limit=2)
            if len(prev_submissions) > 1:
                ndvi_previous = float(prev_submissions[1])
        except:
            pass
        
        # Prepare data for report generation
        report_data = {
            'submission_id': submission.get('id'),
            'farmer_id': submission.get('farmer_id'),
            'job_id': submission.get('job_id'),
            'latitude': submission.get('latitude'),
            'longitude': submission.get('longitude'),
            'timestamp': submission.get('timestamp'),
            'ndvi_current': submission.get('ndvi'),
            'ndvi_previous': ndvi_previous,
            'soil_moisture_before': submission.get('soil_moisture_before'),
            'soil_moisture_after': submission.get('soil_moisture_after'),
            'soil_regen_score': submission.get('soil_regen_score'),
            'validator_name': submission.get('validator_id', current_user.username),
            'validated_at': submission.get('validated_at'),
            'analysis_run_at': submission.get('analysis_run_at'),
            'stage': submission.get('stage'),
            'soil_variable': submission.get('soil_variable'),
            'area_bbox': submission.get('area_bbox'),
            'area_hectares': submission.get('area_hectares'),
            # NEW: Regeneration analysis data
            'confidence_score': submission.get('confidence_score'),
            'regen_index': submission.get('regen_index'),
            'trend_ndvi': submission.get('trend_ndvi'),
            'trend_soil': submission.get('trend_soil'),
            'time_span_days': submission.get('time_span_days'),
            'positive_deltas': submission.get('positive_deltas'),
        }
        
        # Compute full regeneration analysis for report
        try:
            from validators.regen_analysis import compute_regeneration_status
            regen_full = compute_regeneration_status(submission.get('farmer_id'))
            report_data.update({
                'submissions_count': regen_full.get('submissions_count'),
                'avg_ndvi_change': regen_full.get('avg_ndvi_change'),
                'avg_soil_change': regen_full.get('avg_soil_change'),
                'regen_recommendation': regen_full.get('recommendation'),
                'regen_caveat': regen_full.get('caveat')
            })
        except Exception as e:
            logger.warning(f"Could not compute full regen analysis for report: {e}")
            report_data['submissions_count'] = 1
        
        # Generate HTML report
        html_report = generate_html_report(report_data)
        
        logger.info(f"[Validator {current_user.username}] Generated report for submission {submission_id}")
        
        # Return HTML response
        return HTMLResponse(content=html_report, status_code=200)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating report for submission {submission_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate report: {str(e)}"
        )


# ============================================================================
# Helper function to run analysis for validated submissions
# ============================================================================

async def run_analysis_for_submission(submission_id, job_id, farmer_id, file_path, latitude, longitude, area_bbox=None, area_hectares=None):
    """
    Reuses existing NDVI/soil analysis logic and updates the submission with results.
    Sets status to 'completed' when done.
    
    Args:
        submission_id: Database submission ID
        job_id: Job tracking ID
        farmer_id: Farmer identifier
        file_path: Path to video proof
        latitude: Center latitude
        longitude: Center longitude
        area_bbox: Optional list [minLon, minLat, maxLon, maxLat] for area-based analysis
        area_hectares: Optional land size in hectares
    """
    try:
        logger.info(f"[Analysis] Starting for submission {submission_id}, job {job_id}")
        if area_bbox:
            logger.info(f"[Analysis] Area-based: {area_hectares} ha, bbox={area_bbox}")
        
        lat = float(latitude) if latitude not in (None, '', 'None') else None
        lon = float(longitude) if longitude not in (None, '', 'None') else None
        
        # Parse area_bbox if it's a JSON string
        parsed_bbox = None
        if area_bbox:
            try:
                if isinstance(area_bbox, str):
                    import json
                    parsed_bbox = json.loads(area_bbox)
                else:
                    parsed_bbox = area_bbox
            except Exception as e:
                logger.warning(f"[Analysis {submission_id}] Failed to parse area_bbox: {e}")

        # Fetch NDVI (with area support)
        ndvi_val = 0.0
        try:
            if lat is not None and lon is not None:
                ndvi_val = get_ndvi_for_point(lat, lon, None, area_bbox=parsed_bbox)
                logger.info(f"[Analysis {submission_id}] NDVI raw: {ndvi_val}")
                if ndvi_val is None:
                    ndvi_val = 0.0
        except Exception as e:
            logger.warning(f'[Analysis {submission_id}] NDVI error: {e}')
            ndvi_val = 0.0

        # Fetch soil moisture (use center of bbox or point)
        soil_result = None
        try:
            if lat is not None and lon is not None:
                # For soil moisture, use center point (Open-Meteo is point-based)
                # Future enhancement: average multiple points within bbox
                soil_result = get_soil_moisture(lat, lon)
                logger.info(f"[Analysis {submission_id}] Soil result: {soil_result}")
        except Exception as e:
            logger.warning(f'[Analysis {submission_id}] Soil error: {e}')
            soil_result = None

        # Compute soil regeneration score
        soil_regen = None
        try:
            if soil_result and soil_result.get('soil_moisture_before') is not None and soil_result.get('soil_moisture_after') is not None:
                before = float(soil_result.get('soil_moisture_before'))
                after = float(soil_result.get('soil_moisture_after'))
                soil_regen = after - before
            if soil_regen is None and soil_result and soil_result.get('soil_regen_score') is not None:
                soil_regen = float(soil_result.get('soil_regen_score'))
        except Exception:
            soil_regen = None

        # Stage determination
        try:
            nd = float(ndvi_val)
            regen = float(soil_regen) if soil_regen is not None else 0.0
            
            # Fetch historical NDVI
            try:
                prev_ndvi = db.query_last_ndvi(farmer_id, limit=3)
            except Exception:
                prev_ndvi = []

            prev_ok = False
            if len(prev_ndvi) >= 3:
                prev_ok = all((float(x) < nd) for x in prev_ndvi)

            if len(prev_ndvi) >= 3 and nd > 0.6 and regen > 0.05 and prev_ok:
                stage = 'verified'
            elif nd > 0.5 and regen > 0.03:
                stage = 'early_regeneration'
            else:
                stage = 'baseline'
        except Exception:
            stage = 'baseline'

        # Prepare soil data dict
        soil_data = {
            'soil_moisture_before': soil_result.get('soil_moisture_before') if soil_result else 0.0,
            'soil_moisture_after': soil_result.get('soil_moisture_after') if soil_result else 0.0,
            'soil_regen_score': soil_regen if soil_regen is not None else 0.0,
            'variable': soil_result.get('variable') if soil_result else None,
        }

        # ========================================================================
        # REGENERATION ANALYSIS - Compute comprehensive regeneration status
        # ========================================================================
        regen_results = None
        try:
            from validators.regen_analysis import compute_regeneration_status
            regen_results = compute_regeneration_status(farmer_id)
            
            # Override stage with scientifically computed stage
            stage = regen_results['stage'].lower().replace(' ', '_')
            
            logger.info(f"[Analysis {submission_id}] Regen Analysis: Stage={regen_results['stage']}, "
                       f"Confidence={regen_results['confidence_score']:.1f}%, "
                       f"Index={regen_results['regen_index']:.3f}")
        except Exception as e:
            logger.warning(f"[Analysis {submission_id}] Regen analysis failed (using fallback): {e}")
            # Keep the simple stage determination as fallback
            regen_results = None

        # Update submission with analysis results + regeneration metrics
        if regen_results:
            db.update_submission_analysis(
                submission_id, 
                ndvi_val, 
                soil_data, 
                stage,
                confidence_score=regen_results.get('confidence_score'),
                regen_index=regen_results.get('regen_index'),
                trend_ndvi=regen_results.get('trend_ndvi'),
                trend_soil=regen_results.get('trend_soil'),
                time_span_days=regen_results.get('time_span_days'),
                positive_deltas=regen_results.get('positive_deltas'),
                cloud_cover=regen_results.get('avg_cloud_cover')
            )
        else:
            # Fallback: update without regen metrics
            db.update_submission_analysis(submission_id, ndvi_val, soil_data, stage)
        
        logger.info(f"[Analysis {submission_id}] Completed: NDVI={ndvi_val:.3f}, Stage={stage}, Status=completed")
        
        # Update in-memory job store if exists
        if job_id in JOBS:
            JOBS[job_id]['status'] = 'done'
            job_result = {
                'job_id': job_id,
                'farmer_id': farmer_id,
                'ndvi': ndvi_val,
                'soil_regen_score': soil_regen,
                'stage': stage,
            }
            # Add regen results if available
            if regen_results:
                job_result.update({
                    'confidence_score': regen_results.get('confidence_score'),
                    'regen_index': regen_results.get('regen_index'),
                    'recommendation': regen_results.get('recommendation')
                })
            JOBS[job_id]['result'] = job_result
    except Exception as e:
        logger.error(f"[Analysis {submission_id}] Failed: {e}")


# ============================================================================
# Admin endpoints - require 'admin' role
# ============================================================================

@app.post('/admin/analyze/{submission_id}')
async def admin_analyze_submission(
    submission_id: int,
    background_tasks: BackgroundTasks,
    current_user: TokenData = Depends(require_role("admin"))
):
    """
    Admin can manually trigger analysis for any submission, regardless of status.
    Useful for re-running analysis or handling special cases.
    """
    try:
        submission = db.get_submission_by_id(submission_id)
        if not submission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Submission {submission_id} not found"
            )
        
        # Update status to sent_for_analysis
        db.update_submission_status(submission_id, SubmissionStatus.SENT_FOR_ANALYSIS)
        
        # Trigger background analysis
        job_id = submission.get('job_id')
        farmer_id = submission.get('farmer_id')
        file_path = submission.get('file_path')
        latitude = submission.get('latitude')
        longitude = submission.get('longitude')
        
        asyncio.create_task(
            run_analysis_for_submission(
                submission_id, 
                job_id, 
                farmer_id, 
                file_path, 
                latitude, 
                longitude
            )
        )
        
        logger.info(f"[Admin {current_user.username}] Manually triggered analysis for submission {submission_id}")
        
        return {
            'submission_id': submission_id,
            'status': SubmissionStatus.SENT_FOR_ANALYSIS,
            'message': 'Analysis triggered by admin',
            'job_id': job_id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in admin analysis trigger for submission {submission_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to trigger analysis"
        )


@app.get('/admin/report/{submission_id}')
async def admin_generate_report(
    submission_id: int,
    current_user: TokenData = Depends(require_role("admin"))
):
    """
    Admin generates and downloads a PDF report for a completed submission.
    Returns PDF file or JSON summary if PDF generation fails.
    """
    try:
        submission = db.get_submission_by_id(submission_id)
        if not submission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Submission {submission_id} not found"
            )
        
        # For demo purposes, return JSON report
        # In production, generate actual PDF using reportlab or similar
        report = {
            'submission_id': submission_id,
            'job_id': submission.get('job_id'),
            'farmer_id': submission.get('farmer_id'),
            'timestamp': submission.get('timestamp'),
            'status': submission.get('status'),
            'latitude': submission.get('latitude'),
            'longitude': submission.get('longitude'),
            'ndvi': submission.get('ndvi'),
            'soil_moisture_before': submission.get('soil_moisture_before'),
            'soil_moisture_after': submission.get('soil_moisture_after'),
            'soil_regen_score': submission.get('soil_regen_score'),
            'stage': submission.get('stage'),
            'validator_id': submission.get('validator_id'),
            'validated_at': submission.get('validated_at'),
            'analysis_run_at': submission.get('analysis_run_at'),
            'authenticity': submission.get('authenticity'),
            'proof_hash': submission.get('proof_hash'),
        }
        
        logger.info(f"[Admin {current_user.username}] Generated report for submission {submission_id}")
        
        # TODO: Generate actual PDF file here
        # For now, return JSON report
        return {
            'message': 'Report generated (JSON format)',
            'report': report
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating report for submission {submission_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate report"
        )


# ============================================================================
# Protected uploads endpoint - only validators and admins can access videos
# ============================================================================

@app.get('/protected/uploads/{filename}')
async def get_protected_upload(
    filename: str,
    current_user: TokenData = Depends(require_roles(["validator", "admin"]))
):
    """
    Serve uploaded files (videos, images) only to validators and admins.
    NGOs cannot access proof files directly.
    """
    file_path = os.path.join(UPLOAD_DIR, filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found"
        )
    
    # Determine media type based on file extension
    import mimetypes
    media_type, _ = mimetypes.guess_type(file_path)
    
    return FileResponse(
        file_path,
        media_type=media_type or "application/octet-stream",
        filename=filename
    )


@app.get('/job/{job_id}')
def get_job(job_id: str):
    """
    Get job status. Returns workflow status if submission is pending validation.
    This provides backward compatibility while informing about the new workflow.
    """
    job = JOBS.get(job_id)
    if not job:
        return JSONResponse({'status': 'not_found'}, status_code=404)
    
    # If job has workflow_status, provide helpful message
    if job.get('workflow_status') == SubmissionStatus.PENDING_VALIDATION:
        return {
            **job,
            'message': 'Submission is awaiting validator approval. Enable AUTO_ANALYZE=1 for automatic processing, or use the validator portal to approve.',
            'workflow_enabled': True
        }
    
    return job


@app.get('/api/farmer_submissions/{farmer_id}')
def farmer_submissions(
    farmer_id: str,
    current_user: Optional[TokenData] = Depends(get_current_user)
):
    """
    Get submissions for a specific farmer.
    - If not authenticated: Returns basic submission info without video URLs (backward compatibility)
    - NGOs: See their farmer's submissions (status text only, no videos)
    - Validators and admins: See all submissions including video URLs
    """
    # Determine user role (None if not authenticated)
    user_role = current_user.role if current_user else None
    
    # NGO users can only access their own farmer's data
    if user_role == "ngo":
        # In production, validate that the farmer_id belongs to this NGO user
        # For now, we'll allow access but hide video URLs
        pass
    
    subs = []
    try:
        subs = db.get_submissions_by_farmer_with_status(farmer_id)
    except Exception:
        subs = []
    
    out = []
    for s in subs:
        ts = s.get('timestamp')
        try:
            if isinstance(ts, (int, float)):
                import time
                ts_iso = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ts))
            else:
                ts_iso = str(ts)
        except Exception:
            ts_iso = str(ts)
        
        # Build submission response
        submission_data = {
            'id': s.get('id'),
            'job_id': s.get('job_id'),
            'timestamp': ts_iso,
            'ndvi': s.get('ndvi'),
            'soil_regen_score': s.get('soil_regen_score') or s.get('soil_moisture_after'),
            'stage': s.get('stage') or 'pending',
            'status': s.get('status') or 'pending_validation',  # Include workflow status
            'variable_used': s.get('soil_variable'),
            'proof_hash': s.get('proof_hash') or s.get('filename'),
        }
        
        # Only validators and admins can see video URLs
        if user_role in ["validator", "admin"]:
            submission_data['file_url'] = f"/protected/uploads/{os.path.basename(s.get('file_path') or s.get('filename') or s.get('proof_hash') or '')}"
            submission_data['validator_id'] = s.get('validator_id')
            submission_data['validated_at'] = s.get('validated_at')
            submission_data['analysis_run_at'] = s.get('analysis_run_at')
        else:
            # NGOs and unauthenticated users see no video access
            submission_data['file_url'] = None
            if user_role == "ngo":
                submission_data['access_note'] = 'Video access restricted to validators and admins'
        
        out.append(submission_data)
    
    return {'farmer_id': farmer_id, 'submissions': out}


@app.get('/api/farmer_trends/{farmer_id}')
def farmer_trends(farmer_id: str):
    import sqlite3
    from database.db import DB_PATH
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    try:
        c.execute('SELECT timestamp, ndvi, soil_regen_score FROM submissions WHERE farmer_id=? ORDER BY timestamp ASC', (farmer_id,))
        rows = [{'timestamp': r[0], 'ndvi': r[1], 'soil_regen': r[2]} for r in c.fetchall()]
    except Exception:
        rows = []
    conn.close()
    return {'farmer_id': farmer_id, 'trend': rows}


@app.get('/api/farmer_last_location/{farmer_id}')
def farmer_last_location(farmer_id: str):
    """
    Return the most recent saved location and area for a farmer.
    This allows the NGO portal to auto-center the map on the exact farm under monitoring.
    """
    try:
        last = db.get_last_submission(farmer_id)
        if not last:
            return {
                'farmer_id': farmer_id,
                'latitude': None,
                'longitude': None,
                'area_bbox': None,
                'area_hectares': None
            }
        return {
            'farmer_id': farmer_id,
            'latitude': last.get('latitude'),
            'longitude': last.get('longitude'),
            'area_bbox': last.get('area_bbox'),
            'area_hectares': last.get('area_hectares')
        }
    except Exception as e:
        logger.warning('farmer_last_location failed: %s', e)
        return {
            'farmer_id': farmer_id,
            'latitude': None,
            'longitude': None,
            'area_bbox': None,
            'area_hectares': None
        }


@app.get('/debug/submissions_count/{farmer_id}')
def debug_submissions_count(farmer_id: str):
    """Debug: return how many submissions exist for a farmer."""
    try:
        subs = db.get_submissions_by_farmer(farmer_id)
        return {'farmer_id': farmer_id, 'count': len(subs)}
    except Exception as e:
        logger.warning('Debug count failed: %s', e)
        return {'farmer_id': farmer_id, 'count': 0}


@app.get('/debug/last_submission/{farmer_id}')
def debug_last_submission(farmer_id: str):
    """Debug: return the most recent submission row for a farmer or empty if none."""
    try:
        last = db.get_last_submission(farmer_id)
        return {'farmer_id': farmer_id, 'last': last}
    except Exception as e:
        logger.warning('Debug last failed: %s', e)
        return {'farmer_id': farmer_id, 'last': None}


