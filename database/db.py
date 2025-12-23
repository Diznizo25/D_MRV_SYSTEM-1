import sqlite3
import os
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(__file__))
DB_PATH = os.path.join(ROOT, 'submissions.db')


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    
    # Create users table for authentication
    cur.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,
        organization TEXT,
        created_at TEXT NOT NULL,
        is_active INTEGER DEFAULT 1
    )
    ''')
    
    # create table if not exists (basic set)
    cur.execute('''
    CREATE TABLE IF NOT EXISTS submissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id TEXT,
        farmer_id TEXT,
        timestamp TEXT,
        latitude REAL,
        longitude REAL,
        ndvi REAL,
        soil_regen_score REAL,
        authenticity REAL,
        stage TEXT,
        proof_hash TEXT,
        file_path TEXT,
        soil_variable TEXT
    )
    ''')
    conn.commit()

    # ensure columns from newer schema exist; add them if missing
    required_columns = {
        'job_id': 'TEXT',
        'latitude': 'REAL',
        'longitude': 'REAL',
        'ndvi': 'REAL',
        'soil_moisture_before': 'REAL',
        'soil_moisture_after': 'REAL',
        'soil_regen_score': 'REAL',
        'authenticity': 'REAL',
        'stage': 'TEXT',
        'proof_hash': 'TEXT',
        'file_path': 'TEXT',
        'soil_variable': 'TEXT',
        # New workflow fields
        'status': 'TEXT',
        'validator_id': 'TEXT',
        'validated_at': 'TEXT',
        'analysis_run_at': 'TEXT',
        # Area-based analysis fields
        'area_bbox': 'TEXT',
        'area_hectares': 'REAL',
        # GPS validation fields (submitted coordinates vs EXIF extracted)
        'submitted_lat': 'REAL',
        'submitted_lon': 'REAL',
        'exif_lat': 'REAL',
        'exif_lon': 'REAL',
        'gps_distance_meters': 'REAL',
        # Regeneration analysis fields (scientific framework)
        'confidence_score': 'REAL',
        'regen_index': 'REAL',
        'trend_ndvi': 'REAL',
        'trend_soil': 'REAL',
        'time_span_days': 'INTEGER',
        'positive_deltas': 'INTEGER',
        'cloud_cover': 'REAL',
    }
    cur.execute("PRAGMA table_info('submissions')")
    existing = {r[1] for r in cur.fetchall()}
    for col, ctype in required_columns.items():
        if col not in existing:
            try:
                cur.execute(f"ALTER TABLE submissions ADD COLUMN {col} {ctype}")
                conn.commit()
            except Exception:
                # if ALTER fails, ignore to keep init tolerant in dev
                pass
    conn.close()


def save_submission(data: dict):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('''
    INSERT INTO submissions (
        job_id, farmer_id, timestamp, latitude, longitude, ndvi,
        soil_moisture_before, soil_moisture_after, soil_regen_score,
        authenticity, stage, proof_hash, file_path, soil_variable,
        status, validator_id, validated_at, analysis_run_at,
        area_bbox, area_hectares,
        submitted_lat, submitted_lon, exif_lat, exif_lon, gps_distance_meters,
        confidence_score, regen_index, trend_ndvi, trend_soil, time_span_days, positive_deltas, cloud_cover
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        data.get('job_id'),
        data.get('farmer_id'),
        data.get('timestamp'),
        data.get('latitude'),
        data.get('longitude'),
        data.get('ndvi'),
        data.get('soil_moisture_before'),
        data.get('soil_moisture_after'),
        data.get('soil_regen_score'),
        data.get('authenticity'),
        data.get('stage'),
        data.get('proof_hash'),
        data.get('file_path'),
        data.get('soil_variable'),
        data.get('status'),
        data.get('validator_id'),
        data.get('validated_at'),
        data.get('analysis_run_at'),
        data.get('area_bbox'),
        data.get('area_hectares'),
        data.get('submitted_lat'),
        data.get('submitted_lon'),
        data.get('exif_lat'),
        data.get('exif_lon'),
        data.get('gps_distance_meters'),
        data.get('confidence_score'),
        data.get('regen_index'),
        data.get('trend_ndvi'),
        data.get('trend_soil'),
        data.get('time_span_days'),
        data.get('positive_deltas'),
        data.get('cloud_cover'),
    ))
    conn.commit()
    conn.close()


def query_last_ndvi(farmer_id: str, limit: int = 3):
    """Return last `limit` ndvi values for a farmer ordered by timestamp desc.
    Returns a list of floats (may be shorter than limit).
    """
    conn = get_conn()
    cur = conn.cursor()
    # order by timestamp desc (timestamp stored as ISO string)
    cur.execute('SELECT ndvi FROM submissions WHERE farmer_id = ? AND ndvi IS NOT NULL ORDER BY timestamp DESC LIMIT ?', (farmer_id, limit))
    rows = cur.fetchall()
    conn.close()
    out = []
    for r in rows:
        try:
            out.append(float(r['ndvi']))
        except Exception:
            pass
    return out


def get_submissions_for_farmer(farmer_id: str):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('''SELECT id, farmer_id, timestamp, latitude, longitude, ndvi,
                   soil_moisture_before, soil_moisture_after, soil_regen_score,
                   authenticity, stage, proof_hash, file_path
                   FROM submissions WHERE farmer_id = ? ORDER BY id DESC''', (farmer_id,))
    rows = cur.fetchall()
    conn.close()
    out = []
    for r in rows:
        out.append({
            'id': r['id'],
            'farmer_id': r['farmer_id'],
            'timestamp': r['timestamp'],
            'latitude': r['latitude'],
            'longitude': r['longitude'],
            'ndvi': r['ndvi'],
            'soil_moisture_before': r['soil_moisture_before'],
            'soil_moisture_after': r['soil_moisture_after'],
            'soil_regen_score': r['soil_regen_score'],
            'authenticity': r['authenticity'],
            'stage': r['stage'],
            'proof_hash': r['proof_hash'],
            'soil_variable': r['soil_variable'],
            'file_url': None if not r['file_path'] else f"/uploads/{os.path.basename(r['file_path'])}",
        })
    return out


def get_last_ndvi_values(farmer_id: str, limit: int = 5):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('SELECT ndvi FROM submissions WHERE farmer_id = ? AND ndvi IS NOT NULL ORDER BY id DESC LIMIT ?', (farmer_id, limit))
    rows = cur.fetchall()
    conn.close()
    return [r['ndvi'] for r in rows if r['ndvi'] is not None]


def get_submissions_by_farmer(farmer_id: str):
    """Return submissions ordered ascending by timestamp for a farmer."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('SELECT * FROM submissions WHERE farmer_id = ? ORDER BY timestamp ASC', (farmer_id,))
    rows = cur.fetchall()
    conn.close()
    out = []
    for r in rows:
        out.append({
            'id': r['id'],
            'farmer_id': r['farmer_id'],
            'timestamp': r['timestamp'],
            'latitude': r['latitude'],
            'longitude': r['longitude'],
            'ndvi': r['ndvi'],
            'soil_moisture_before': r['soil_moisture_before'],
            'soil_moisture_after': r['soil_moisture_after'],
            'soil_regen_score': r['soil_regen_score'],
            'authenticity': r['authenticity'],
            'stage': r['stage'],
            'proof_hash': r['proof_hash'],
            'soil_variable': r['soil_variable'],
            'file_path': r['file_path'],
        })
    return out


def get_last_submission(farmer_id: str):
    """Return the most recent submission row for a farmer or None."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('SELECT * FROM submissions WHERE farmer_id = ? ORDER BY id DESC LIMIT 1', (farmer_id,))
    r = cur.fetchone()
    conn.close()
    if not r:
        return None
    return {k: r[k] for k in r.keys()}


# ============================================================================
# New workflow helper functions for 3-role system (ngo, validator, admin)
# ============================================================================

def get_submission_by_id(submission_id: int):
    """Get a single submission by ID. Returns dict or None."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('SELECT * FROM submissions WHERE id = ?', (submission_id,))
    r = cur.fetchone()
    conn.close()
    if not r:
        return None
    return {k: r[k] for k in r.keys()}


def get_submissions_by_status(status: str):
    """Get all submissions with a specific status (e.g., 'pending_validation')."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('SELECT * FROM submissions WHERE status = ? ORDER BY timestamp DESC', (status,))
    rows = cur.fetchall()
    conn.close()
    out = []
    for r in rows:
        out.append({k: r[k] for k in r.keys()})
    return out


def update_submission_status(submission_id: int, status: str, validator_id: str = None):
    """Update submission status and optionally set validator_id and validated_at timestamp."""
    conn = get_conn()
    cur = conn.cursor()
    timestamp = datetime.utcnow().isoformat() + 'Z'
    
    if validator_id:
        cur.execute('''
            UPDATE submissions 
            SET status = ?, validator_id = ?, validated_at = ?
            WHERE id = ?
        ''', (status, validator_id, timestamp, submission_id))
    else:
        cur.execute('UPDATE submissions SET status = ? WHERE id = ?', (status, submission_id))
    
    conn.commit()
    conn.close()


def update_submission_analysis(submission_id: int, ndvi: float, soil_data: dict, stage: str, 
                              confidence_score: float = None, regen_index: float = None,
                              trend_ndvi: float = None, trend_soil: float = None,
                              time_span_days: int = None, positive_deltas: int = None,
                              cloud_cover: float = None):
    """Update submission with analysis results and regeneration metrics, set analysis_run_at timestamp."""
    conn = get_conn()
    cur = conn.cursor()
    timestamp = datetime.utcnow().isoformat() + 'Z'
    
    cur.execute('''
        UPDATE submissions 
        SET ndvi = ?, 
            soil_moisture_before = ?,
            soil_moisture_after = ?,
            soil_regen_score = ?,
            soil_variable = ?,
            stage = ?,
            analysis_run_at = ?,
            status = ?,
            confidence_score = ?,
            regen_index = ?,
            trend_ndvi = ?,
            trend_soil = ?,
            time_span_days = ?,
            positive_deltas = ?,
            cloud_cover = ?
        WHERE id = ?
    ''', (
        ndvi,
        soil_data.get('soil_moisture_before'),
        soil_data.get('soil_moisture_after'),
        soil_data.get('soil_regen_score'),
        soil_data.get('variable'),
        stage,
        timestamp,
        'completed',
        confidence_score,
        regen_index,
        trend_ndvi,
        trend_soil,
        time_span_days,
        positive_deltas,
        cloud_cover,
        submission_id
    ))
    
    conn.commit()
    conn.close()


# ============================================================================
# User Management Functions
# ============================================================================

def create_user(username: str, email: str, password_hash: str, role: str, organization: str = None):
    """Create a new user account"""
    conn = get_conn()
    cur = conn.cursor()
    
    try:
        cur.execute('''
            INSERT INTO users (username, email, password_hash, role, organization, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (username, email, password_hash, role, organization, datetime.utcnow().isoformat() + 'Z'))
        
        conn.commit()
        user_id = cur.lastrowid
        conn.close()
        return user_id
    except sqlite3.IntegrityError as e:
        conn.close()
        if 'username' in str(e):
            raise ValueError("Username already exists")
        elif 'email' in str(e):
            raise ValueError("Email already exists")
        else:
            raise ValueError("User creation failed")


def get_user_by_username(username: str):
    """Get user by username"""
    conn = get_conn()
    cur = conn.cursor()
    
    cur.execute('SELECT * FROM users WHERE username = ?', (username,))
    row = cur.fetchone()
    conn.close()
    
    if row:
        return dict(row)
    return None


def get_user_by_email(email: str):
    """Get user by email"""
    conn = get_conn()
    cur = conn.cursor()
    
    cur.execute('SELECT * FROM users WHERE email = ?', (email,))
    row = cur.fetchone()
    conn.close()
    
    if row:
        return dict(row)
    return None


def update_user_password(user_id: int, new_password_hash: str):
    """Update user password"""
    conn = get_conn()
    cur = conn.cursor()
    
    cur.execute('UPDATE users SET password_hash = ? WHERE id = ?', (new_password_hash, user_id))
    conn.commit()
    conn.close()


def deactivate_user(user_id: int):
    """Deactivate a user account"""
    conn = get_conn()
    cur = conn.cursor()
    
    cur.execute('UPDATE users SET is_active = 0 WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()


def get_all_users(role: str = None):
    """Get all users, optionally filtered by role"""
    conn = get_conn()
    cur = conn.cursor()
    
    if role:
        cur.execute('SELECT * FROM users WHERE role = ? ORDER BY created_at DESC', (role,))
    else:
        cur.execute('SELECT * FROM users ORDER BY created_at DESC')
    
    rows = cur.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]


def get_submissions_by_farmer_with_status(farmer_id: str):
    """Get all submissions for a farmer, including status and workflow fields."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('SELECT * FROM submissions WHERE farmer_id = ? ORDER BY timestamp DESC', (farmer_id,))
    rows = cur.fetchall()
    conn.close()
    out = []
    for r in rows:
        out.append({k: r[k] for k in r.keys()})
    return out


# ============================================================================
# GPS Validation Helper Functions
# ============================================================================

def validate_gps_distance(sub_lat: float, sub_lon: float, exif_lat: float, exif_lon: float) -> float:
    """
    Calculate the haversine distance in meters between two GPS coordinates.
    
    Args:
        sub_lat: Submitted latitude (degrees)
        sub_lon: Submitted longitude (degrees)
        exif_lat: EXIF extracted latitude (degrees)
        exif_lon: EXIF extracted longitude (degrees)
    
    Returns:
        Distance in meters between the two points
    
    Formula:
        Uses haversine formula to calculate great-circle distance between two points on a sphere
        given their longitudes and latitudes.
    """
    import math
    
    # Earth's radius in meters
    R = 6371000
    
    # Convert degrees to radians
    lat1_rad = math.radians(sub_lat)
    lat2_rad = math.radians(exif_lat)
    delta_lat = math.radians(exif_lat - sub_lat)
    delta_lon = math.radians(exif_lon - sub_lon)
    
    # Haversine formula
    a = (math.sin(delta_lat / 2) ** 2 + 
         math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    distance = R * c
    return distance


