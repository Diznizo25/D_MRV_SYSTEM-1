# GPS Accuracy Guide for DMRV System

## ⚠️ CRITICAL: GPS Accuracy is Essential

The entire land verification system depends on **accurate GPS coordinates**. If your phone shows you in the wrong country, city, or even wrong side of town, **all proofs will be rejected**.

---

## 🔴 Common Problem: "I'm in Isiolo, Kenya but GPS shows Spain"

This happens when your phone uses **Wi-Fi/IP-based positioning** instead of **GPS satellites**.

### Why This Happens:
- Location mode set to "Battery Saving" (Wi-Fi only)
- GPS disabled or not working
- Indoors with no satellite signal
- Browser using cached/IP location

---

## ✅ Solution: Enable High-Accuracy GPS

### On Android:

#### 1. Enable Location Services
```
Settings → Location → Turn ON
```

#### 2. Set to High Accuracy Mode
```
Settings → Location → Location Mode → High Accuracy
(or "Device only" for GPS-only mode)
```

#### 3. Enable for Chrome/Browser
```
Settings → Apps → Chrome → Permissions → Location → Allow
```

#### 4. Grant Website Permission
- When the website asks for location, tap **"Allow"**
- If you blocked it before:
  - Chrome: Tap lock icon in address bar → Permissions → Location → Allow

---

### On iPhone/iOS:

#### 1. Enable Location Services
```
Settings → Privacy → Location Services → Turn ON
```

#### 2. Enable for Safari/Browser
```
Settings → Safari → Location → Ask or Allow
```

#### 3. Enable Precise Location
```
Settings → Privacy → Location Services → Safari → Precise Location → ON
```

---

## 🧪 How to Test GPS Accuracy

### Step 1: Open the DMRV App
- Navigate to NGO Portal
- Look for the **Location** section under Farmer ID

### Step 2: Click "Use My Location"
- Wait 10-30 seconds
- Watch for accuracy indicator

### Step 3: Check the Accuracy Badge
- **🟢 Green (<10m)**: EXCELLENT - Submit proofs with confidence
- **🟡 Yellow (10-30m)**: GOOD - Acceptable for submissions
- **🔴 Red (>30m)**: POOR - DO NOT SUBMIT YET

### Step 4: Verify Your Location
- Check the map marker position
- Coordinates should match your actual location
- **Isiolo, Kenya coordinates**: ~0.3° N, 37.6° E
- **Kenya boundaries**: 
  - Latitude: -4.7° to 5.1°
  - Longitude: 33.9° to 42.0°

---

## 🚨 Warning Signs of Bad GPS

### Immediate Red Flags:
❌ **Accuracy >100 meters** - Using Wi-Fi positioning, not GPS  
❌ **Location in wrong country** - Definitely Wi-Fi/IP location  
❌ **Coordinates outside Kenya** - System will reject  
❌ **No accuracy shown** - GPS not working  

### What to Do:
1. **Go outside** - GPS needs clear sky view
2. **Wait 30-60 seconds** - Satellites take time to lock
3. **Check location mode** - Must be "High Accuracy"
4. **Restart location** - Click "Use My Location" again
5. **Close other apps** - Camera/maps apps can block GPS

---

## 📱 Optimal GPS Conditions

### Best Results:
- ✅ Outdoors with clear sky view
- ✅ Location mode: High Accuracy
- ✅ Phone held steady for 30+ seconds
- ✅ No tall buildings/trees blocking sky
- ✅ Good mobile network signal

### Avoid:
- ❌ Indoors or under roof
- ❌ Dense tree cover
- ❌ Between tall buildings
- ❌ Moving vehicle (unless stopped)
- ❌ Battery saving mode

---

## 🔧 Troubleshooting Steps

### Problem: GPS shows wrong country/city

**Solution:**
```
1. Settings → Location → Mode → High Accuracy
2. Close all apps
3. Restart phone
4. Go outside
5. Open DMRV app
6. Wait 60 seconds before clicking "Use My Location"
```

### Problem: Accuracy always >100m

**Solution:**
```
1. Turn OFF Wi-Fi scanning:
   Settings → Location → Wi-Fi scanning → OFF
2. Use "Device Only" or "GPS Only" mode
3. Clear browser cache:
   Chrome → Settings → Privacy → Clear browsing data
4. Ensure GPS has clear sky view
```

### Problem: Permission denied error

**Solution:**
```
1. Chrome → Settings → Site settings → Location → Clear & reset
2. Or: Address bar → Lock icon → Permissions → Location → Allow
3. Reload page and grant permission when asked
```

### Problem: GPS times out (no location after 30s)

**Solution:**
```
1. Go outside immediately
2. Hold phone away from body
3. Point top of phone at sky
4. Wait up to 60 seconds
5. Try "🔧 GPS Info" button to diagnose
```

---

## 🎯 Expected Accuracy Levels

| Accuracy | Method | Quality | Use? |
|----------|--------|---------|------|
| <5m | GPS + DGPS | Excellent | ✅ Yes |
| 5-10m | GPS satellites | Very Good | ✅ Yes |
| 10-20m | GPS satellites | Good | ✅ Yes |
| 20-30m | GPS (partial) | Acceptable | ⚠️ OK |
| 30-100m | GPS + Wi-Fi | Poor | ❌ No |
| >100m | Wi-Fi/IP only | Very Poor | ❌ No |
| >1000m | IP geolocation | Useless | ❌ No |

---

## 📊 Using the GPS Diagnostic Tools

### 🔧 GPS Info Button
Location: Below the map, next to "Use My Location"

**What it shows:**
- Geolocation API availability
- Current protocol (HTTP/HTTPS)
- Device information
- Browser permissions status

**How to use:**
1. Click "🔧 GPS Info"
2. Read the diagnostic report
3. Follow the suggested solutions
4. Try "Use My Location" again

### 🧪 Test Camera Button
Location: Video Proof section

**What it tests:**
- Camera API support
- Detected cameras and microphones
- Supported video formats
- Permission status

---

## 🌍 Understanding Your Coordinates

### Isiolo, Kenya Reference:
- **Latitude**: 0.3542° N (0.3° to 0.4°)
- **Longitude**: 37.5821° E (37.5° to 37.7°)

### Kenya Regions (approximate):
- **Nairobi**: -1.29°, 36.82°
- **Mombasa**: -4.05°, 39.67°
- **Kisumu**: -0.09°, 34.77°
- **Eldoret**: 0.51°, 35.27°
- **Turkana**: 3.12°, 35.60°

### If your coordinates show:
- **Europe (40°N+)**: Definitely wrong - using IP location
- **Asia/Middle East (20°N+)**: Wrong - check location settings
- **South of -5°**: Not in Kenya
- **West of 33° or East of 42°**: Not in Kenya

---

## 📝 Pre-Submission Checklist

Before submitting any proof, verify:

- [ ] Location mode is "High Accuracy"
- [ ] GPS accuracy is <30 meters
- [ ] Coordinates are in Kenya (lat: -5 to 5, lon: 33 to 42)
- [ ] Map marker shows correct location
- [ ] Green or yellow accuracy badge visible
- [ ] You are outdoors or have clear sky view
- [ ] Video will be recorded at this exact location

**If ANY checkbox is unchecked, DO NOT SUBMIT.**

---

## 🆘 Still Having Issues?

### Contact Information:
- **Report GPS issues**: [System Administrator]
- **Include in report**:
  - Phone model and Android version
  - Browser name and version
  - Screenshot of GPS diagnostic (🔧 GPS Info)
  - Screenshot of accuracy badge
  - Your approximate location (city/region)

### Emergency Backup:
If GPS consistently fails:
1. Use a dedicated GPS app (e.g., "GPS Test", "GPS Status")
2. Wait for GPS lock (shows satellites)
3. Note the coordinates
4. Enter manually in DMRV system
5. Explain in submission notes

**Note**: Manual entry is NOT tamper-proof and may require additional validation.

---

## 🔐 Why GPS Accuracy Matters

### Land Verification Requirements:
- **Proof of location**: Must match claimed farm coordinates
- **EXIF validation**: Video metadata GPS compared to submitted GPS
- **Anti-fraud**: Prevents location spoofing
- **Carbon credits**: Accurate area measurement required
- **Legal compliance**: Land boundary verification

### Rejection Criteria:
- GPS distance >30m between submitted and EXIF coordinates
- Coordinates outside claimed region
- Accuracy >100m (indicates Wi-Fi positioning)
- Coordinates in different country
- No GPS data in video EXIF

---

## 📚 Additional Resources

- **Leaflet Map Documentation**: https://leafletjs.com
- **Geolocation API**: https://developer.mozilla.org/en-US/docs/Web/API/Geolocation_API
- **GPS Accuracy Guide**: https://www.gps.gov/systems/gps/performance/accuracy/

---

**Last Updated**: November 1, 2025  
**Version**: 1.0  
**System**: DMRV Proof Capture PWA
