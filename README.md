DMRV MVP - Digital Monitoring, Reporting & Verification System

## Quick Start

### 1️⃣ Create Your Account

Navigate to: **http://localhost:8000/static/signup.html**

- Choose your role (NGO, Validator, or Admin)
- Create username and password
- Your account is stored securely in the database

### 2️⃣ Login

Navigate to: **http://localhost:8000/**

- Enter your username and password
- Automatically redirected to your role-specific portal

## Setup

1. Create a Python virtual environment and activate it.
2. Install dependencies:

```powershell
pip install -r requirements.txt
```

## Running

Start the FastAPI server:

```powershell
# Set environment variables
$env:SENTINELHUB_CLIENT_ID = "your-client-id"
$env:SENTINELHUB_CLIENT_SECRET = "your-client-secret"
$env:REAL_NDVI = "1"
$env:REAL_SOIL = "1"
$env:AUTO_ANALYZE = "0"

# Start server
python -m uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

Environment variables

- **REAL_NDVI=1** - Enable real Sentinel Hub NDVI processing
- **REAL_SOIL=1** - Enable Open-Meteo soil calls
- **AUTO_ANALYZE=0** - Enforce validation workflow (default)
- **AUTO_ANALYZE=1** - Auto-run analysis without validation (legacy mode)
- **SENTINELHUB_CLIENT_ID** - Your Sentinel Hub client ID
- **SENTINELHUB_CLIENT_SECRET** - Your Sentinel Hub client secret

## 🔐 User Authentication System

The system features complete user registration and authentication:

- ✅ **Sign Up**: Create account with username, email, password
- ✅ **Secure Login**: Bcrypt password hashing
- ✅ **Role-Based Access**: NGO, Validator, Admin roles
- ✅ **JWT Tokens**: Secure session management
- ✅ **Database Storage**: User data persisted in SQLite

📖 **Full Documentation**: See `docs/authentication.md`

Example job response

{
  "job_id": "<hex>",
  "farmer_id": "Abdul25",
  "timestamp": "2025-10-20T12:00:00Z",
  "ndvi": 0.64,
  "soil_regen_score": 0.045,
  "stage": "early_regeneration",
  "variable_used": "soil_moisture_0_1cm"
}

## 3-Role Workflow

The system now supports a complete validation workflow with three user roles and dedicated web portals.

### Web Portal System

Access the system at `http://localhost:8000/` to see the login page.

**Portal URLs:**
- Sign Up: `http://localhost:8000/static/signup.html`
- Login: `http://localhost:8000/` or `http://localhost:8000/static/login.html`
- NGO Portal: `http://localhost:8000/static/ngo_portal.html`
- Validator Portal: `http://localhost:8000/static/validator_portal.html`
- Admin Portal: `http://localhost:8000/static/admin_portal.html`

### Roles

1. **NGO** - Submits farmer proof submissions
2. **Validator** - Reviews and validates submissions before analysis
3. **Admin** - Full access, can manually trigger analysis and generate reports

### Authentication

All endpoints now require JWT authentication. To obtain a token:

```bash
POST /token
Content-Type: application/x-www-form-urlencoded

username=ngo_user&password=any
```

Demo users:
- `ngo_user` (role: ngo)
- `validator_user` (role: validator)
- `admin_user` (role: admin)

### Demo Credentials

For testing purposes, you can use these credentials (authentication currently accepts any password):

- **NGO User**: Username: `ngo_user` (or any username) with role `ngo`
- **Validator User**: Username: `validator_user` (or any username) with role `validator`
- **Admin User**: Username: `admin_user` (or any username) with role `admin`

**Note:** The login page auto-fills the username when you select a role for convenience.

### Complete Workflow Example

1. **Start the server:**
   ```bash
   uvicorn app:app --reload
   ```

2. **NGO Submits Proof:**
   - Navigate to `http://localhost:8000/`
   - Login as `ngo_user`
   - Fill in farmer ID, coordinates, and upload a video file
   - Click "Submit Proof"
   - Submission appears in table with status "pending_validation"
   - Logout

3. **Validator Reviews:**
   - Login as `validator_user`
   - See pending submission in the "Pending Submissions" grid
   - Click video thumbnail to preview
   - Click "Approve" button (or "Reject" if invalid)
   - Approved submission moves to "Validated Submissions" grid
   - Click "Trigger Analysis" to send for AI processing
   - Logout

4. **Admin Oversight:**
   - Login as `admin_user`
   - View dashboard statistics (counts by status)
   - See all submissions in the table
   - Filter by status using dropdown
   - Can manually trigger analysis or view reports
   - Download JSON reports for completed submissions

### Workflow States


Submissions progress through these statuses:
- `pending_validation` - Initial state after NGO submission
- `validated` - Approved by validator
- `sent_for_analysis` - Analysis (NDVI/soil) is running
- `completed` - Analysis finished, results available
- `rejected` - Rejected by validator (optional)

### NGO Endpoints

**POST /submit-proof-async** (requires NGO role)
- Submit farmer proof with video/image
- Automatically sets status to `pending_validation`
- Returns: `{"job_id": "...", "status": "received", "message": "Submission received, awaiting validation."}`
- Fields: farmer_id, latitude, longitude, file (multipart/form-data)

**GET /api/farmer_submissions/{farmer_id}** (requires authentication)
- NGOs can view their farmer's submissions with status text only (no video access)
- Returns submission status, NDVI results, stage, but `file_url` is null for NGO users

### API Authentication

All workflow endpoints require JWT authentication via Bearer token:

```bash
# Get token
curl -X POST "http://localhost:8000/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=validator_user&password=any&role=validator"

# Use token in requests
curl -X GET "http://localhost:8000/validator/submissions" \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"
```

**Note:** The NGO submission endpoint (`/submit-proof-async`) supports both authenticated and unauthenticated requests for backward compatibility. When unauthenticated and `AUTO_ANALYZE=1`, analysis runs automatically.

### Environment Variables

- `AUTO_ANALYZE`: Set to `'1'` to auto-analyze unauthenticated submissions (default: `'0'` to enforce workflow)
- `REAL_NDVI`: Set to `'1'` to use real Sentinel Hub NDVI calculation
- `REAL_SOIL`: Set to `'1'` to use real soil organic carbon estimation
- `SENTINELHUB_CLIENT_ID`: Your Sentinel Hub client ID
- `SENTINELHUB_CLIENT_SECRET`: Your Sentinel Hub client secret

### Validator Endpoints

**GET /validator/submissions** (requires validator or admin role)
- List all submissions with status=`pending_validation`
- Returns array with submission details and protected video URLs

**POST /validator/validate/{submission_id}** (requires validator or admin role)
- Approve or reject a submission
- Body: `{"action": "approve", "notes": "optional"}`
- If approved, status → `validated`
- If rejected, status → `rejected`

**POST /validator/send_for_analysis/{submission_id}** (requires validator or admin role)
- Trigger NDVI/soil analysis for a validated submission
- Reuses existing analysis pipeline
- Status: `validated` → `sent_for_analysis` → `completed`
- Analysis runs in background

### Admin Endpoints

**POST /admin/analyze/{submission_id}** (requires admin role)
- Manually trigger analysis for any submission (bypasses validation status check)
- Useful for re-running analysis or special cases

**GET /admin/report/{submission_id}** (requires admin role)
- Generate and download PDF report (currently returns JSON summary)
- Includes all submission details, NDVI, soil data, validation info

### Protected Resources

**GET /protected/uploads/{filename}** (requires validator or admin role)
- Access uploaded proof videos/images
- NGOs cannot access these files directly
- Validators and admins receive protected URLs like `/protected/uploads/abc123_video.webm`

### Access Control Summary

| Endpoint | NGO | Validator | Admin |
|----------|-----|-----------|-------|
| POST /submit-proof-async | ✓ | ✗ | ✗ |
| GET /api/farmer_submissions | ✓ (status only) | ✓ (full access) | ✓ (full access) |
| GET /validator/submissions | ✗ | ✓ | ✓ |
| POST /validator/validate | ✗ | ✓ | ✓ |
| POST /validator/send_for_analysis | ✗ | ✓ | ✓ |
| POST /admin/analyze | ✗ | ✗ | ✓ |
| GET /admin/report | ✗ | ✗ | ✓ |
| GET /protected/uploads | ✗ | ✓ | ✓ |

Endpoints (Legacy - unchanged)

- GET /job/{job_id} - job status and result
- GET /api/farmer_trends/{farmer_id} - chronological trend data for charting

Notes

- NDVI is computed via Sentinel Hub with JSON/Statistics attempts and a GeoTIFF Process API fallback. It is always numeric; 0.0 is used as a safe fallback.
- Soil moisture is fetched from Open-Meteo ERA5 archive with forecast fallback; returned values are numeric.
- Verified stage requires 3 prior NDVI measurements all lower than the current NDVI to guard against false positives.
- All submissions now track workflow metadata: status, validator_id, validated_at, analysis_run_at

Endpoints

- POST /submit-proof-async  (multipart/form-data) fields: farmer_id, latitude, longitude, file
- GET /job/{job_id} - job status and result
- GET /api/farmer_submissions/{farmer_id} - list of submissions (job_id, timestamp, ndvi, soil_regen_score, stage, variable_used)
- GET /api/farmer_trends/{farmer_id} - chronological trend data for charting

Notes

- NDVI is computed via Sentinel Hub with JSON/Statistics attempts and a GeoTIFF Process API fallback. It is always numeric; 0.0 is used as a safe fallback.
- Soil moisture is fetched from Open-Meteo ERA5 archive with forecast fallback; returned values are numeric.
- Verified stage requires 3 prior NDVI measurements all lower than the current NDVI to guard against false positives.
