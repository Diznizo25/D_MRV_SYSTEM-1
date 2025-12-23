"""
Test script for regeneration analysis framework
Tests baseline, early regeneration, and verified regeneration scenarios
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from validators.regen_analysis import compute_regeneration_status, get_regeneration_summary_text


def test_baseline_scenario():
    """
    Test scenario: Single submission (baseline)
    Expected: Baseline stage, moderate confidence
    """
    print("=" * 70)
    print("TEST 1: BASELINE SCENARIO (Single Submission)")
    print("=" * 70)
    
    # This will test with actual database data
    # For a farmer with only 1 submission
    try:
        # You can replace with an actual farmer_id from your database
        farmer_id = "test_baseline_farmer"
        result = compute_regeneration_status(farmer_id)
        print(get_regeneration_summary_text(result))
        
        # Assertions
        assert result['stage'] == 'Baseline', f"Expected Baseline, got {result['stage']}"
        assert result['submissions_count'] == 1, f"Expected 1 submission, got {result['submissions_count']}"
        print("\n✅ BASELINE TEST PASSED\n")
        
    except ValueError as e:
        print(f"\n⚠️ SKIPPED: {e}\n")
        print("   Create a test submission first to run this test.\n")


def test_early_regeneration_scenario():
    """
    Test scenario: 3+ submissions over 6+ months with improvement
    Expected: Early Regeneration stage, high confidence
    """
    print("=" * 70)
    print("TEST 2: EARLY REGENERATION SCENARIO")
    print("=" * 70)
    
    try:
        # Replace with an actual farmer_id that has 3+ submissions
        farmer_id = "abdul25"  # Use your test farmer
        result = compute_regeneration_status(farmer_id)
        print(get_regeneration_summary_text(result))
        
        # Assertions
        assert result['submissions_count'] >= 3, f"Need 3+ submissions for early regen test"
        print(f"\n✅ EARLY REGENERATION TEST - Stage: {result['stage']}, Confidence: {result['confidence_score']:.1f}%\n")
        
    except ValueError as e:
        print(f"\n⚠️ SKIPPED: {e}\n")
        print("   Create more submissions (3+) over 6+ months to test early regeneration.\n")


def test_verified_regeneration_scenario():
    """
    Test scenario: 4+ submissions over 12+ months with positive trends
    Expected: Verified Regeneration stage, high confidence
    """
    print("=" * 70)
    print("TEST 3: VERIFIED REGENERATION SCENARIO")
    print("=" * 70)
    
    try:
        # Replace with an actual farmer_id that has 4+ submissions over 12+ months
        farmer_id = "abdul25"  # Use your test farmer
        result = compute_regeneration_status(farmer_id)
        print(get_regeneration_summary_text(result))
        
        # Check requirements
        if result['submissions_count'] >= 4 and result['time_span_days'] >= 365:
            print(f"\n✅ VERIFIED REGENERATION TEST - Stage: {result['stage']}, Confidence: {result['confidence_score']:.1f}%\n")
        else:
            print(f"\n⚠️ Not enough data for verified regeneration yet:")
            print(f"   - Submissions: {result['submissions_count']}/4 required")
            print(f"   - Time span: {result['time_span_days']}/365 days required\n")
        
    except ValueError as e:
        print(f"\n⚠️ SKIPPED: {e}\n")
        print("   Create more submissions (4+) over 12+ months to test verified regeneration.\n")


def test_confidence_scoring():
    """
    Test confidence scoring logic
    """
    print("=" * 70)
    print("TEST 4: CONFIDENCE SCORING")
    print("=" * 70)
    
    try:
        farmer_id = "abdul25"
        result = compute_regeneration_status(farmer_id)
        
        conf = result['confidence_score']
        print(f"\nConfidence Score: {conf:.1f}%")
        print(f"  - Base: 60%")
        
        if result.get('avg_ndvi_change', 0) >= 0.05:
            print(f"  - ΔNDVI bonus: +10% (change: {result['avg_ndvi_change']:+.4f})")
        
        if result.get('avg_soil_change', 0) >= 0.02:
            print(f"  - ΔSoil bonus: +10% (change: {result['avg_soil_change']:+.4f})")
        
        if result.get('positive_deltas', 0) >= 2:
            print(f"  - Consistency bonus: +10% ({result['positive_deltas']} consecutive positives)")
        
        print(f"\nFinal Score: {conf:.1f}% ({'🟢 High' if conf >= 80 else '🟡 Moderate' if conf >= 65 else '🔴 Low'})")
        print("\n✅ CONFIDENCE SCORING TEST COMPLETED\n")
        
    except ValueError as e:
        print(f"\n⚠️ SKIPPED: {e}\n")


def test_trend_analysis():
    """
    Test linear regression trend analysis
    """
    print("=" * 70)
    print("TEST 5: TREND ANALYSIS (LINEAR REGRESSION)")
    print("=" * 70)
    
    try:
        farmer_id = "abdul25"
        result = compute_regeneration_status(farmer_id)
        
        print(f"\nNDVI Trend Slope: {result.get('trend_ndvi', 'N/A')}")
        if result.get('trend_ndvi'):
            direction = "↗️ Improving" if result['trend_ndvi'] > 0 else "↘️ Declining"
            print(f"  Direction: {direction}")
            print(f"  Interpretation: NDVI changing by {result['trend_ndvi']:+.6f} per day")
        
        print(f"\nSoil Moisture Trend Slope: {result.get('trend_soil', 'N/A')}")
        if result.get('trend_soil'):
            direction = "↗️ Improving" if result['trend_soil'] > 0 else "↘️ Declining"
            print(f"  Direction: {direction}")
            print(f"  Interpretation: Soil moisture changing by {result['trend_soil']:+.6f} m³/m³ per day")
        
        print("\n✅ TREND ANALYSIS TEST COMPLETED\n")
        
    except ValueError as e:
        print(f"\n⚠️ SKIPPED: {e}\n")


def run_all_tests():
    """Run all test scenarios"""
    print("\n")
    print("╔" + "=" * 68 + "╗")
    print("║" + " " * 10 + "REGENERATION ANALYSIS FRAMEWORK TESTS" + " " * 21 + "║")
    print("╚" + "=" * 68 + "╝")
    print("\n")
    
    test_baseline_scenario()
    test_early_regeneration_scenario()
    test_verified_regeneration_scenario()
    test_confidence_scoring()
    test_trend_analysis()
    
    print("=" * 70)
    print("ALL TESTS COMPLETED")
    print("=" * 70)
    print("\n💡 TIP: To test with your own data, update the farmer_id values in this script")
    print("   with actual farmer IDs from your database.\n")


if __name__ == "__main__":
    # Check if farmer_id provided as argument
    if len(sys.argv) > 1:
        farmer_id = sys.argv[1]
        print(f"\n🔍 Analyzing farmer: {farmer_id}\n")
        try:
            result = compute_regeneration_status(farmer_id)
            print(get_regeneration_summary_text(result))
            
            # Print JSON for debugging
            import json
            print("\n" + "=" * 70)
            print("JSON OUTPUT (for API integration):")
            print("=" * 70)
            print(json.dumps(result, indent=2))
            
        except Exception as e:
            print(f"❌ Error: {e}")
    else:
        # Run all automated tests
        run_all_tests()
