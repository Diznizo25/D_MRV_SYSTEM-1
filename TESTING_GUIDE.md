# 🧪 Testing Guide: Area-Based NDVI Analysis

## Quick Test Scenarios

### Test 1: Point-Based (Backward Compatibility) ✅
**Objective**: Verify old workflow still works without area input

1. **Login as NGO**: http://localhost:8000/static/ngo_portal.html
   - Username: `abdul25` (or create new NGO user)
   
2. **Submit Proof**:
   - Farmer ID: `Abdul25`
   - Location: Auto-detected (or manual: lat=-1.2719, lon=36.8569)
   - **Leave "Land Area" EMPTY** ← Key test point
   - Record video with nonce
   - Upload
   
3. **Expected Result**:
   - Submission saved without area_bbox/area_hectares
   - Database: `area_bbox = NULL, area_hectares = NULL`

4. **Validator Flow**:
   - Login as validator
   - Approve submission
   - Trigger analysis
   - Generate report

5. **Report Check**:
   - ❌ Should NOT show "Area Under Regeneration" section
   - ✅ Should show: "Analysis Type: Point-based (single location)"
   - Terminal logs: "Using point-based NDVI analysis"

---

### Test 2: Area-Based (0.5 hectares) ✅
**Objective**: Test new area-based functionality

1. **Login as NGO**: http://localhost:8000/static/ngo_portal.html

2. **Submit Proof**:
   - Farmer ID: `Abdul25`
   - Location: Auto-detected
   - **Land Area: 0.5** ← Key test point
   - Notice preview appears: "Analysis Area: ~71m × 71m area (36.8565, -1.2725, 36.8573, -1.2715)"
   - Record video with nonce
   - Upload

3. **Expected Result**:
   - Submission saved WITH area data
   - Database: `area_bbox = '[36.8565, -1.2725, 36.8573, -1.2715]', area_hectares = 0.5`
   - Terminal logs: "Area-based analysis enabled: 0.5 ha, bbox=..."

4. **Validator Flow**:
   - Approve submission
   - Trigger analysis
   - Terminal should show: "Using area-based NDVI analysis: bbox=[...]"
   - Wait for completion

5. **Report Check**:
   - ✅ Should show: "📐 Area Under Regeneration: 0.5 hectares (~71m × 71m)"
   - ✅ Should show: "Analysis Type: Area-based (averaged over bounding box)"
   - ✅ NDVI section mentions: "Analysis Coverage: Area-averaged over 0.5 hectares"

---

### Test 3: Area-Based (1.0 hectare) ✅
**Objective**: Test larger area

1. **Submit with Land Area: 1.0**
2. **Preview shows**: ~100m × 100m area
3. **Analysis uses larger bbox**
4. **Report shows**: 1.0 hectares (~100m × 100m)

---

### Test 4: Mixed Workflow (Point + Area) ✅
**Objective**: Verify both types work in same system

1. **First submission**: Point-based (no area)
2. **Second submission**: Area-based (0.5 ha)
3. **Third submission**: Area-based (1.0 ha)
4. **Generate reports for all three**
5. **Verify**: Each report correctly shows its analysis type

---

## Expected Terminal Logs

### Point-Based Submission:
```
INFO: [Job abc123] Submission saved with status=pending_validation for farmer=Abdul25
INFO: [Analysis] Starting for submission 25, job abc123
INFO: [NDVI] Using point-based analysis: lat=-1.2719, lon=36.8569
INFO: [NDVI] bbox=[36.8564, -1.2724, 36.8574, -1.2714] calling statistics API
INFO: [Analysis 25] NDVI raw: 0.4912
```

### Area-Based Submission (0.5 ha):
```
INFO: [Job def456] Submission saved with status=pending_validation for farmer=Abdul25
INFO: [Job def456] Area-based analysis enabled: 0.5 ha, bbox=[36.8565, -1.2725, 36.8573, -1.2715]
INFO: [Analysis] Starting for submission 26, job def456
INFO: [Analysis] Area-based: 0.5 ha, bbox=[36.8565, -1.2725, 36.8573, -1.2715]
INFO: [NDVI] Using area-based analysis: bbox=[36.8565, -1.2725, 36.8573, -1.2715]
INFO: [NDVI] bbox=[36.8565, -1.2725, 36.8573, -1.2715] calling statistics API
INFO: [Analysis 26] NDVI raw: 0.5234
```

---

## Validation Checklist

### Database ✅
- [ ] `area_bbox` column exists (TEXT type)
- [ ] `area_hectares` column exists (REAL type)
- [ ] Old submissions have NULL values (backward compatibility)
- [ ] New area submissions have JSON bbox string

### Frontend ✅
- [ ] Area input field appears in NGO portal
- [ ] Preview updates when area is entered
- [ ] Bbox coordinates calculated correctly
- [ ] Form submits with area_bbox and area_hectares

### Backend ✅
- [ ] `/submit-proof-async` accepts area parameters
- [ ] Area data saved to database
- [ ] Area data passed to analysis function
- [ ] NDVI function uses bbox when provided

### Analysis ✅
- [ ] Point-based: Uses small bbox around single point
- [ ] Area-based: Uses full provided bbox
- [ ] Logs show analysis type correctly
- [ ] NDVI values returned successfully

### Reports ✅
- [ ] Point-based reports: No area section
- [ ] Area-based reports: Show hectares and dimensions
- [ ] NDVI section mentions area-averaging when applicable
- [ ] Data provenance still shows Sentinel Hub

---

## Troubleshooting

### Issue: Area preview not showing
- **Check**: JavaScript console for errors
- **Fix**: Ensure lat/lon are detected before entering area

### Issue: Bbox not calculated
- **Check**: `calculateBoundingBox()` function in ngo_portal.html
- **Fix**: Verify formula: `side = sqrt(10000 * hectares)`

### Issue: NDVI analysis still point-based
- **Check**: Terminal logs for "Using area-based analysis"
- **Check**: Database has area_bbox value
- **Fix**: Ensure area_bbox passed through analysis workflow

### Issue: Report doesn't show area
- **Check**: `report_data` includes `area_bbox` and `area_hectares`
- **Fix**: Verify report generator extracts area data

---

## Success Criteria

✅ **Point-based submissions work as before** (backward compatibility)
✅ **Area-based submissions store bbox correctly** (new feature)
✅ **NDVI analysis uses appropriate bbox** (functionality)
✅ **Reports distinguish analysis type** (clarity)
✅ **No breaking changes to existing code** (stability)

---

## Test Data Examples

### Point-Based (Legacy):
```json
{
  "farmer_id": "Abdul25",
  "latitude": -1.2719,
  "longitude": 36.8569,
  "area_hectares": null,
  "area_bbox": null
}
```

### Area-Based (0.5 ha):
```json
{
  "farmer_id": "Abdul25",
  "latitude": -1.2719,
  "longitude": 36.8569,
  "area_hectares": 0.5,
  "area_bbox": "[36.8565, -1.2725, 36.8573, -1.2715]"
}
```

### Area-Based (1.0 ha):
```json
{
  "farmer_id": "Abdul25",
  "latitude": -1.2719,
  "longitude": 36.8569,
  "area_hectares": 1.0,
  "area_bbox": "[36.8564, -1.2729, 36.8574, -1.2709]"
}
```

---

## Ready to Test! 🚀

1. Refresh browser (clear cache if needed)
2. Navigate to NGO portal
3. Try submitting with and without area
4. Check terminal logs
5. Generate reports
6. Compare results

**Expected outcome**: System works seamlessly with both analysis types, providing more accurate results for area-based submissions while maintaining full backward compatibility! 🎉
