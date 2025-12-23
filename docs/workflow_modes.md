# Workflow Modes

The D-MRV system supports two operational modes to accommodate both legacy frontends and the new 3-role validation workflow.

## Mode 1: Auto-Analysis (Legacy Mode)

**When to use:** For backward compatibility with existing frontends (like `index.html`) that expect immediate analysis results.

**How to enable:**
```bash
# Set environment variable
$env:AUTO_ANALYZE = "1"
```

**Behavior:**
- Unauthenticated submissions trigger analysis automatically
- Job status changes from `queued` → `processing` → `done`
- Results appear immediately
- **No validation workflow** - submissions skip validator approval

**User Experience:**
1. User submits proof via old frontend
2. System immediately analyzes the submission
3. Results display within 30-60 seconds
4. User sees NDVI, soil scores, authenticity report

## Mode 2: Validation Workflow (Default)

**When to use:** For production with proper validation controls and the new portal system.

**How to enable:**
```bash
# Set environment variable (this is the default)
$env:AUTO_ANALYZE = "0"
```

**Behavior:**
- All submissions start with status `pending_validation`
- Job status remains `queued` with `workflow_status: pending_validation`
- Validators must approve submissions before analysis runs
- Full audit trail with validator information

**User Experience:**
1. NGO submits proof → Status: "Awaiting Validator Approval"
2. Old frontend shows alert explaining workflow
3. New portal frontends show in pending submissions queue
4. Validator logs in → Reviews → Approves submission
5. Validator clicks "Trigger Analysis" → Analysis runs
6. Admin can view all submissions and override if needed

## Frontend Handling

### Old Frontends (index.html, script.js, script.v3.js)

When workflow mode is enabled:
- Polling `/job/{job_id}` detects `workflow_enabled: true`
- Alert shows: "Submission successful! Your proof is now awaiting validator approval."
- Status displays: "✅ Submitted - Awaiting Validator Approval"
- No infinite polling - stops after detecting workflow mode
- Form clears automatically

### New Portal Frontends

Built specifically for workflow mode:
- **login.html**: Role-based authentication
- **ngo_portal.html**: Submission interface with status badges
- **validator_portal.html**: Approval workflow with pending/validated grids
- **admin_portal.html**: Dashboard with statistics and oversight

## Switching Between Modes

You can switch modes at any time by changing the `AUTO_ANALYZE` environment variable and restarting the server.

**To enable auto-analysis for testing:**
```powershell
$env:AUTO_ANALYZE = "1"
uvicorn app:app --reload
```

**To enforce validation workflow (recommended for production):**
```powershell
$env:AUTO_ANALYZE = "0"
uvicorn app:app --reload
```

## API Response Examples

### Legacy Mode (AUTO_ANALYZE=1)
```json
{
  "job_id": "abc123",
  "status": "done",
  "result": {
    "ndvi": 0.65,
    "soil_regen_score": 78,
    "authenticity": "PASS"
  }
}
```

### Workflow Mode (AUTO_ANALYZE=0)
```json
{
  "job_id": "abc123",
  "status": "queued",
  "workflow_status": "pending_validation",
  "workflow_enabled": true,
  "message": "Submission is awaiting validator approval. Enable AUTO_ANALYZE=1 for automatic processing, or use the validator portal to approve.",
  "stages": ["received"]
}
```

## Recommendations

- **Development/Testing**: Use AUTO_ANALYZE=1 for quick feedback loops
- **Production**: Use AUTO_ANALYZE=0 (default) to enforce proper validation
- **Mixed Environment**: Use portal system for controlled workflow, keep legacy frontends working with clear messaging
- **Mobile Apps**: Build with portal authentication or use AUTO_ANALYZE=1 for demo modes
