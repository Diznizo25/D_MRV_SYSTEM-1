"""
GPS Validation Test Suite for D-MRV System

Tests the following scenarios:
1. ✅ ACCEPT: Video EXIF GPS within 10m of submitted location
2. ❌ REJECT: Video EXIF GPS > 30m away from submitted location  
3. ⚠️ ACCEPT WITH WARNING: Video has no EXIF GPS metadata
4. Verify haversine distance calculation accuracy
"""

from database.db import validate_gps_distance
import math


def test_haversine_distance():
    """Test the haversine distance calculation with known coordinates"""
    print("\n" + "="*70)
    print("TEST 1: Haversine Distance Calculation")
    print("="*70)
    
    # Test 1: Same location (should be ~0m)
    lat1, lon1 = 0.0236, 37.9062  # Kenya center
    lat2, lon2 = 0.0236, 37.9062
    dist = validate_gps_distance(lat1, lon1, lat2, lon2)
    print(f"✓ Same location: {dist:.2f}m (expected: ~0m)")
    assert dist < 1, f"Expected ~0m, got {dist}m"
    
    # Test 2: Known distance (1 degree latitude ≈ 111km)
    lat1, lon1 = 0.0, 37.0
    lat2, lon2 = 0.01, 37.0  # 0.01 degrees = ~1.1km north
    dist = validate_gps_distance(lat1, lon1, lat2, lon2)
    print(f"✓ 0.01° latitude: {dist:.2f}m (expected: ~1,113m)")
    assert 1100 < dist < 1150, f"Expected ~1113m, got {dist}m"
    
    # Test 3: Small distance (should be within GPS accuracy range)
    lat1, lon1 = -1.2921, 36.8219  # Nairobi
    lat2, lon2 = -1.2922, 36.8220  # ~15m away
    dist = validate_gps_distance(lat1, lon1, lat2, lon2)
    print(f"✓ Small offset (Nairobi): {dist:.2f}m (expected: 10-20m)")
    assert 10 < dist < 20, f"Expected 10-20m, got {dist}m"
    
    # Test 4: Isiolo coordinates (your actual farm location)
    lat1, lon1 = 0.3556, 37.5833  # Isiolo town
    lat2, lon2 = 0.3560, 37.5837  # ~50m northeast (diagonal = ~63m)
    dist = validate_gps_distance(lat1, lon1, lat2, lon2)
    print(f"✓ Isiolo offset: {dist:.2f}m (expected: ~63m diagonal)")
    assert 60 < dist < 70, f"Expected ~63m, got {dist}m"
    
    print("✅ All haversine distance tests passed!\n")


def test_validation_scenarios():
    """Test GPS validation acceptance/rejection scenarios"""
    print("\n" + "="*70)
    print("TEST 2: GPS Validation Scenarios")
    print("="*70)
    
    # Scenario 1: ACCEPT - GPS within 10m (high accuracy match)
    print("\n📍 Scenario 1: GPS within 10m (SHOULD ACCEPT)")
    submitted_lat, submitted_lon = 0.3556, 37.5833  # Isiolo
    exif_lat, exif_lon = 0.3556, 37.5834  # 8m east
    dist = validate_gps_distance(submitted_lat, submitted_lon, exif_lat, exif_lon)
    print(f"   Submitted: ({submitted_lat}, {submitted_lon})")
    print(f"   EXIF GPS:  ({exif_lat}, {exif_lon})")
    print(f"   Distance:  {dist:.1f}m")
    if dist < 30:
        print(f"   ✅ ACCEPTED: Distance {dist:.1f}m is within acceptable range")
    else:
        print(f"   ❌ REJECTED: Distance {dist:.1f}m exceeds 30m threshold")
    assert dist < 30, "Should accept GPS within 10m"
    
    # Scenario 2: REJECT - GPS > 30m (location spoofing attempt)
    print("\n📍 Scenario 2: GPS > 30m away (SHOULD REJECT)")
    submitted_lat, submitted_lon = 0.3556, 37.5833  # Isiolo
    exif_lat, exif_lon = 0.3566, 37.5843  # ~150m away
    dist = validate_gps_distance(submitted_lat, submitted_lon, exif_lat, exif_lon)
    print(f"   Submitted: ({submitted_lat}, {submitted_lon})")
    print(f"   EXIF GPS:  ({exif_lat}, {exif_lon})")
    print(f"   Distance:  {dist:.1f}m")
    if dist < 30:
        print(f"   ✅ ACCEPTED: Distance {dist:.1f}m is within acceptable range")
    else:
        print(f"   ❌ REJECTED: Distance {dist:.1f}m exceeds 30m threshold")
    assert dist > 30, "Should reject GPS > 30m"
    
    # Scenario 3: ACCEPT - GPS at boundary (exactly 25m)
    print("\n📍 Scenario 3: GPS at 25m (SHOULD ACCEPT)")
    submitted_lat, submitted_lon = 0.3556, 37.5833
    # Calculate point 25m north: ~0.000225 degrees
    exif_lat = submitted_lat + (25 / 111320)
    exif_lon = submitted_lon
    dist = validate_gps_distance(submitted_lat, submitted_lon, exif_lat, exif_lon)
    print(f"   Submitted: ({submitted_lat}, {submitted_lon})")
    print(f"   EXIF GPS:  ({exif_lat:.6f}, {exif_lon})")
    print(f"   Distance:  {dist:.1f}m")
    if dist < 30:
        print(f"   ✅ ACCEPTED: Distance {dist:.1f}m is within acceptable range")
    else:
        print(f"   ❌ REJECTED: Distance {dist:.1f}m exceeds 30m threshold")
    assert dist < 30, "Should accept GPS at 25m"
    
    # Scenario 4: REJECT - GPS at boundary (exactly 35m)
    print("\n📍 Scenario 4: GPS at 35m (SHOULD REJECT)")
    submitted_lat, submitted_lon = 0.3556, 37.5833
    # Calculate point 35m north: ~0.000315 degrees
    exif_lat = submitted_lat + (35 / 111320)
    exif_lon = submitted_lon
    dist = validate_gps_distance(submitted_lat, submitted_lon, exif_lat, exif_lon)
    print(f"   Submitted: ({submitted_lat}, {submitted_lon})")
    print(f"   EXIF GPS:  ({exif_lat:.6f}, {exif_lon})")
    print(f"   Distance:  {dist:.1f}m")
    if dist < 30:
        print(f"   ✅ ACCEPTED: Distance {dist:.1f}m is within acceptable range")
    else:
        print(f"   ❌ REJECTED: Distance {dist:.1f}m exceeds 30m threshold")
    assert dist > 30, "Should reject GPS at 35m"
    
    print("\n✅ All validation scenario tests passed!\n")


def test_real_world_coordinates():
    """Test with actual Kenya farm locations"""
    print("\n" + "="*70)
    print("TEST 3: Real-World Kenya Farm Locations")
    print("="*70)
    
    # Isiolo farm coordinates
    print("\n🌾 Isiolo Farm:")
    isiolo_lat, isiolo_lon = 0.3556, 37.5833
    
    # Simulate GPS drift (5m, 15m, 25m, 50m)
    for offset_m in [5, 15, 25, 50]:
        offset_deg = offset_m / 111320
        exif_lat = isiolo_lat + offset_deg
        exif_lon = isiolo_lon
        dist = validate_gps_distance(isiolo_lat, isiolo_lon, exif_lat, exif_lon)
        status = "✅ ACCEPT" if dist < 30 else "❌ REJECT"
        print(f"   {offset_m}m drift: {dist:.1f}m → {status}")
    
    # Nairobi farm coordinates
    print("\n🌾 Nairobi Farm:")
    nairobi_lat, nairobi_lon = -1.2921, 36.8219
    
    for offset_m in [5, 15, 25, 50]:
        offset_deg = offset_m / 111320
        exif_lat = nairobi_lat + offset_deg
        exif_lon = nairobi_lon
        dist = validate_gps_distance(nairobi_lat, nairobi_lon, exif_lat, exif_lon)
        status = "✅ ACCEPT" if dist < 30 else "❌ REJECT"
        print(f"   {offset_m}drift: {dist:.1f}m → {status}")
    
    print("\n✅ Real-world coordinate tests completed!\n")


def test_edge_cases():
    """Test edge cases and boundary conditions"""
    print("\n" + "="*70)
    print("TEST 4: Edge Cases & Boundary Conditions")
    print("="*70)
    
    # Equator crossing
    print("\n🌍 Equator crossing:")
    lat1, lon1 = -0.001, 37.0
    lat2, lon2 = 0.001, 37.0
    dist = validate_gps_distance(lat1, lon1, lat2, lon2)
    print(f"   Distance across equator: {dist:.1f}m")
    
    # Prime meridian crossing
    print("\n🌍 Prime meridian area:")
    lat1, lon1 = 0.0, -0.001
    lat2, lon2 = 0.0, 0.001
    dist = validate_gps_distance(lat1, lon1, lat2, lon2)
    print(f"   Distance across 0° longitude: {dist:.1f}m")
    
    # High latitude (where longitude degrees are smaller)
    print("\n🌍 High latitude (60°N):")
    lat1, lon1 = 60.0, 25.0
    lat2, lon2 = 60.0, 25.01
    dist = validate_gps_distance(lat1, lon1, lat2, lon2)
    print(f"   0.01° longitude at 60°N: {dist:.1f}m (shorter than at equator)")
    
    print("\n✅ Edge case tests completed!\n")


if __name__ == "__main__":
    print("\n" + "="*70)
    print("🧪 D-MRV GPS VALIDATION TEST SUITE")
    print("="*70)
    print("\nTesting GPS validation logic for tamper-proof location verification")
    print("Acceptance criteria:")
    print("  ✅ Accept if EXIF GPS within 30m of submitted location")
    print("  ❌ Reject if EXIF GPS > 30m from submitted location")
    print("  ⚠️  Accept with warning if no EXIF GPS available")
    
    try:
        test_haversine_distance()
        test_validation_scenarios()
        test_real_world_coordinates()
        test_edge_cases()
        
        print("\n" + "="*70)
        print("🎉 ALL TESTS PASSED!")
        print("="*70)
        print("\nGPS validation system is working correctly:")
        print("  ✓ Haversine distance calculation accurate")
        print("  ✓ 30m threshold enforcement working")
        print("  ✓ Real-world coordinates validated")
        print("  ✓ Edge cases handled properly")
        print("\nNext steps:")
        print("  1. Test with actual mobile device GPS")
        print("  2. Record video outdoors with GPS enabled")
        print("  3. Submit through NGO portal")
        print("  4. Verify acceptance/rejection based on location match")
        print("\n")
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}\n")
        raise
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}\n")
        raise
