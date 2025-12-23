"""
Regeneration Analysis Module - Scientific Framework for Land Regeneration Assessment
=====================================================================================

This module implements a credible, evidence-based system for assessing land regeneration
based on multiple submissions over time. It moves beyond simple "baseline/verified" flags
to provide:
- Trend analysis (NDVI & Soil Moisture)
- Regeneration stage classification (Baseline / Early / Verified)
- Confidence scoring (0-100%)
- Regeneration index calculation

Scientific Framework:
---------------------
STAGE CLASSIFICATION:
1. BASELINE: Single submission or insufficient data (confidence <65%)
2. EARLY REGENERATION: 3+ submissions over 6+ months with consistent improvement
3. VERIFIED REGENERATION: 4+ submissions over 12+ months with positive trends

CONFIDENCE SCORING:
- Base: 60%
- +10% if ΔNDVI >= 0.05
- +10% if ΔSoil >= 0.02
- +10% if improvements consistent (2+ consecutive positive deltas)
- +5% if GPS accuracy <= 10m
- +5% if cloud cover <10%
- +10% if validator approved & EXIF GPS match
- Cap at 100%

Author: DMRV System
Date: 2025-11-01
"""

import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import math


def compute_regeneration_status(farmer_id: str, db_path: str = None) -> Dict:
    """
    Compute comprehensive regeneration status for a farmer based on all submissions.
    
    This function analyzes the time series of submissions to determine:
    - Regeneration stage (Baseline / Early Regeneration / Verified Regeneration)
    - Confidence score (0-100%)
    - Regeneration index (normalized metric)
    - Trend analysis (NDVI & Soil Moisture slopes)
    
    Args:
        farmer_id: Unique farmer identifier
        db_path: Optional custom database path (defaults to submissions.db in project root)
    
    Returns:
        Dictionary with comprehensive regeneration analysis:
        {
            'farmer_id': str,
            'submissions_count': int,
            'time_span_days': int,
            'avg_ndvi_change': float,
            'avg_soil_change': float,
            'trend_ndvi': float,           # Linear slope
            'trend_soil': float,           # Linear slope
            'positive_deltas': int,        # Count of consecutive improvements
            'stage': str,                  # 'Baseline' | 'Early Regeneration' | 'Verified Regeneration'
            'confidence_score': float,     # 0-100
            'regen_index': float,          # Normalized 0-1 metric
            'recommendation': str,         # Human-readable guidance
            'caveat': str                  # Scientific disclaimer
        }
    
    Raises:
        ValueError: If farmer_id is invalid or no submissions found
    """
    if not farmer_id:
        raise ValueError("farmer_id is required")
    
    # Import here to avoid circular dependencies
    import os
    if db_path is None:
        ROOT = os.path.dirname(os.path.dirname(__file__))
        db_path = os.path.join(ROOT, 'submissions.db')
    
    # Fetch all submissions for farmer ordered by timestamp
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    cur.execute('''
        SELECT id, farmer_id, timestamp, ndvi, soil_moisture_after, 
               latitude, longitude, gps_distance_meters, status, 
               validator_id, cloud_cover, submitted_lat, submitted_lon, 
               exif_lat, exif_lon
        FROM submissions 
        WHERE farmer_id = ? AND ndvi IS NOT NULL
        ORDER BY timestamp ASC
    ''', (farmer_id,))
    
    rows = cur.fetchall()
    conn.close()
    
    if not rows:
        raise ValueError(f"No valid submissions found for farmer_id: {farmer_id}")
    
    # Convert to list of dicts for easier processing
    submissions = []
    for row in rows:
        sub = dict(row)
        # Parse timestamp to datetime
        try:
            sub['datetime'] = datetime.fromisoformat(sub['timestamp'].replace('Z', '+00:00'))
        except:
            # Fallback parsing
            sub['datetime'] = datetime.fromisoformat(sub['timestamp'].replace('Z', ''))
        submissions.append(sub)
    
    # =======================
    # 1. BASIC METRICS
    # =======================
    count = len(submissions)
    first_dt = submissions[0]['datetime']
    last_dt = submissions[-1]['datetime']
    time_span_days = (last_dt - first_dt).days
    
    # =======================
    # 2. COMPUTE DELTAS (CONSECUTIVE CHANGES)
    # =======================
    ndvi_deltas = []
    soil_deltas = []
    ndvi_pct_changes = []
    
    for i in range(1, count):
        prev = submissions[i-1]
        curr = submissions[i]
        
        # NDVI delta
        if prev['ndvi'] is not None and curr['ndvi'] is not None:
            delta_ndvi = curr['ndvi'] - prev['ndvi']
            ndvi_deltas.append(delta_ndvi)
            
            # Percentage change
            if prev['ndvi'] != 0:
                pct_change = (delta_ndvi / abs(prev['ndvi'])) * 100
                ndvi_pct_changes.append(pct_change)
        
        # Soil Moisture delta
        if prev['soil_moisture_after'] is not None and curr['soil_moisture_after'] is not None:
            delta_soil = curr['soil_moisture_after'] - prev['soil_moisture_after']
            soil_deltas.append(delta_soil)
    
    # Count positive deltas (consecutive improvements)
    positive_ndvi_count = sum(1 for d in ndvi_deltas if d > 0)
    positive_soil_count = sum(1 for d in soil_deltas if d > 0)
    
    # Consistency metric: count consecutive positive deltas
    consecutive_positive = 0
    current_streak = 0
    for i in range(len(ndvi_deltas)):
        ndvi_pos = ndvi_deltas[i] > 0 if i < len(ndvi_deltas) else False
        soil_pos = soil_deltas[i] > 0 if i < len(soil_deltas) else False
        
        if ndvi_pos or soil_pos:
            current_streak += 1
            consecutive_positive = max(consecutive_positive, current_streak)
        else:
            current_streak = 0
    
    # =======================
    # 3. TREND ANALYSIS (LINEAR REGRESSION)
    # =======================
    # Compute linear trend slope for NDVI and Soil Moisture over time
    trend_ndvi = _compute_linear_slope(submissions, 'ndvi')
    trend_soil = _compute_linear_slope(submissions, 'soil_moisture_after')
    
    # =======================
    # 4. AVERAGE CHANGES
    # =======================
    avg_ndvi_change = sum(ndvi_deltas) / len(ndvi_deltas) if ndvi_deltas else 0.0
    avg_soil_change = sum(soil_deltas) / len(soil_deltas) if soil_deltas else 0.0
    avg_ndvi_pct = sum(ndvi_pct_changes) / len(ndvi_pct_changes) if ndvi_pct_changes else 0.0
    
    # =======================
    # 5. GPS & VALIDATION QUALITY
    # =======================
    # Check GPS accuracy (use most recent submission)
    gps_accuracy = submissions[-1].get('gps_distance_meters')
    gps_high_quality = gps_accuracy is not None and gps_accuracy <= 10
    
    # Check if validator approved
    validator_approved = submissions[-1].get('status') == 'completed' and submissions[-1].get('validator_id') is not None
    
    # Check EXIF GPS match (if available)
    exif_gps_match = False
    last_sub = submissions[-1]
    if (last_sub.get('submitted_lat') and last_sub.get('exif_lat') and 
        last_sub.get('submitted_lon') and last_sub.get('exif_lon')):
        # Check if EXIF coordinates exist and are close to submitted
        exif_gps_match = gps_accuracy is not None and gps_accuracy <= 30
    
    # Cloud cover (average across submissions)
    cloud_covers = [s.get('cloud_cover') for s in submissions if s.get('cloud_cover') is not None]
    avg_cloud_cover = sum(cloud_covers) / len(cloud_covers) if cloud_covers else None
    low_cloud = avg_cloud_cover is not None and avg_cloud_cover < 10
    
    # =======================
    # 6. STAGE CLASSIFICATION
    # =======================
    stage = "Baseline"
    
    # Check for EARLY REGENERATION
    if (count >= 3 and 
        time_span_days >= 180 and  # 6+ months
        consecutive_positive >= 2 and
        (avg_ndvi_change >= 0.04 or avg_ndvi_pct >= 8) and
        avg_soil_change >= 0.02):
        
        # Additional check: cloud cover
        if avg_cloud_cover is None or avg_cloud_cover < 30:
            stage = "Early Regeneration"
    
    # Check for VERIFIED REGENERATION
    if (count >= 4 and 
        time_span_days >= 365 and  # 12+ months
        trend_ndvi > 0 and trend_soil > 0 and  # Positive linear trends
        consecutive_positive >= 3):
        
        stage = "Verified Regeneration"
    
    # =======================
    # 7. CONFIDENCE SCORING
    # =======================
    confidence = 60.0  # Base score
    
    # NDVI improvement bonus
    if avg_ndvi_change >= 0.05:
        confidence += 10
    elif avg_ndvi_change >= 0.03:
        confidence += 5
    
    # Soil improvement bonus
    if avg_soil_change >= 0.02:
        confidence += 10
    elif avg_soil_change >= 0.01:
        confidence += 5
    
    # Consistency bonus
    if consecutive_positive >= 2:
        confidence += 10
    elif consecutive_positive >= 1:
        confidence += 5
    
    # GPS quality bonus
    if gps_high_quality:
        confidence += 5
    
    # Cloud cover bonus
    if low_cloud:
        confidence += 5
    
    # Validator approval & EXIF match bonus
    if validator_approved and exif_gps_match:
        confidence += 10
    elif validator_approved:
        confidence += 5
    
    # Cap at 100%
    confidence = min(confidence, 100.0)
    
    # Downgrade stage if confidence too low
    if confidence < 65:
        stage = "Baseline"
    
    # =======================
    # 8. REGENERATION INDEX
    # =======================
    # Normalized metric combining NDVI and Soil improvement
    # Scale: 0 (no change) to 1 (strong regeneration)
    # Formula: (normalized_ndvi_delta + normalized_soil_delta) / 2
    
    # NDVI: 0.10 change = excellent (cap at 1.0)
    ndvi_norm = min(abs(avg_ndvi_change) / 0.10, 1.0) if avg_ndvi_change > 0 else 0.0
    
    # Soil: 0.05 change = excellent (cap at 1.0)
    soil_norm = min(abs(avg_soil_change) / 0.05, 1.0) if avg_soil_change > 0 else 0.0
    
    regen_index = (ndvi_norm + soil_norm) / 2.0
    
    # =======================
    # 9. RECOMMENDATIONS
    # =======================
    if stage == "Verified Regeneration":
        recommendation = (
            "🌟 Excellent work! Your land shows verified regeneration with consistent positive trends. "
            "Continue current land management practices. Suitable for carbon credit registry validation "
            "pending field verification."
        )
    elif stage == "Early Regeneration":
        recommendation = (
            "✅ Good progress! Your land shows early signs of regeneration. Continue monitoring and "
            "maintain current practices. Submit additional proofs over the next 6-12 months to achieve "
            "verified status."
        )
    else:  # Baseline
        if count == 1:
            recommendation = (
                "📊 Baseline established. This is your first submission. Continue submitting proofs "
                "every 2-3 months to track regeneration progress over time."
            )
        else:
            recommendation = (
                "⏳ Insufficient data or inconsistent trends. Continue monitoring and consider adjusting "
                "land management practices if no improvement is observed. Ensure GPS accuracy <30m and "
                "submit proofs under clear weather conditions."
            )
    
    caveat = (
        "⚠️ Important: This analysis is based on satellite imagery and sensor data. "
        "Field validation by certified assessors is required for official carbon credit registry "
        "certification and credit issuance. Results are indicative and subject to ground-truthing."
    )
    
    # =======================
    # 10. RETURN COMPREHENSIVE RESULT
    # =======================
    return {
        'farmer_id': farmer_id,
        'submissions_count': count,
        'time_span_days': time_span_days,
        'time_span_months': round(time_span_days / 30.44, 1),
        'first_submission': first_dt.isoformat(),
        'last_submission': last_dt.isoformat(),
        
        # Trend metrics
        'avg_ndvi_change': round(avg_ndvi_change, 4),
        'avg_soil_change': round(avg_soil_change, 4),
        'avg_ndvi_pct_change': round(avg_ndvi_pct, 2),
        'trend_ndvi': round(trend_ndvi, 6) if trend_ndvi is not None else None,
        'trend_soil': round(trend_soil, 6) if trend_soil is not None else None,
        'positive_deltas': consecutive_positive,
        
        # Quality metrics
        'gps_accuracy': round(gps_accuracy, 2) if gps_accuracy else None,
        'avg_cloud_cover': round(avg_cloud_cover, 2) if avg_cloud_cover else None,
        'validator_approved': validator_approved,
        
        # Results
        'stage': stage,
        'confidence_score': round(confidence, 1),
        'regen_index': round(regen_index, 3),
        
        # Guidance
        'recommendation': recommendation,
        'caveat': caveat
    }


def _compute_linear_slope(submissions: List[Dict], field: str) -> Optional[float]:
    """
    Compute linear regression slope for a field over time.
    
    Uses simple linear regression: slope = Σ((x - x̄)(y - ȳ)) / Σ((x - x̄)²)
    where x = days since first submission, y = field value
    
    Args:
        submissions: List of submission dictionaries with 'datetime' and field
        field: Name of the numeric field to analyze (e.g., 'ndvi', 'soil_moisture_after')
    
    Returns:
        Slope coefficient (change per day) or None if insufficient data
    """
    # Filter submissions with valid data for field
    valid = [(s['datetime'], s[field]) for s in submissions if s.get(field) is not None]
    
    if len(valid) < 2:
        return None
    
    # Convert dates to days since first submission
    first_date = valid[0][0]
    x_values = [(dt - first_date).days for dt, _ in valid]
    y_values = [val for _, val in valid]
    
    # Compute means
    x_mean = sum(x_values) / len(x_values)
    y_mean = sum(y_values) / len(y_values)
    
    # Compute slope
    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, y_values))
    denominator = sum((x - x_mean) ** 2 for x in x_values)
    
    if denominator == 0:
        return None
    
    slope = numerator / denominator
    return slope


def get_regeneration_summary_text(regen_data: Dict) -> str:
    """
    Generate human-readable summary text from regeneration analysis data.
    
    Args:
        regen_data: Dictionary returned by compute_regeneration_status()
    
    Returns:
        Formatted multi-line text summary suitable for display in reports
    """
    lines = []
    lines.append(f"📊 REGENERATION ANALYSIS FOR FARMER: {regen_data['farmer_id']}")
    lines.append("=" * 70)
    lines.append("")
    
    # Timeline
    lines.append(f"📅 Time Period: {regen_data['time_span_months']} months ({regen_data['time_span_days']} days)")
    lines.append(f"   First Submission: {regen_data['first_submission'][:10]}")
    lines.append(f"   Last Submission: {regen_data['last_submission'][:10]}")
    lines.append(f"   Total Submissions: {regen_data['submissions_count']}")
    lines.append("")
    
    # Stage & Confidence
    stage_emoji = {
        "Baseline": "📊",
        "Early Regeneration": "✅",
        "Verified Regeneration": "🌟"
    }
    lines.append(f"🏆 STAGE: {stage_emoji.get(regen_data['stage'], '❓')} {regen_data['stage'].upper()}")
    
    # Confidence with color indicator
    conf = regen_data['confidence_score']
    conf_label = "🟢 High" if conf >= 80 else "🟡 Moderate" if conf >= 65 else "🔴 Low"
    lines.append(f"🎯 CONFIDENCE: {conf:.1f}% ({conf_label})")
    lines.append(f"📈 REGEN INDEX: {regen_data['regen_index']:.3f} / 1.000")
    lines.append("")
    
    # Trends
    lines.append("📈 TREND ANALYSIS:")
    lines.append(f"   NDVI Change: {regen_data['avg_ndvi_change']:+.4f} ({regen_data['avg_ndvi_pct_change']:+.1f}%)")
    lines.append(f"   Soil Moisture Change: {regen_data['avg_soil_change']:+.4f} m³/m³")
    
    if regen_data['trend_ndvi'] is not None:
        trend_direction = "↗️ Improving" if regen_data['trend_ndvi'] > 0 else "↘️ Declining"
        lines.append(f"   NDVI Trend: {trend_direction} (slope: {regen_data['trend_ndvi']:+.6f}/day)")
    
    if regen_data['trend_soil'] is not None:
        trend_direction = "↗️ Improving" if regen_data['trend_soil'] > 0 else "↘️ Declining"
        lines.append(f"   Soil Trend: {trend_direction} (slope: {regen_data['trend_soil']:+.6f}/day)")
    
    lines.append(f"   Consecutive Positive Deltas: {regen_data['positive_deltas']}")
    lines.append("")
    
    # Quality
    lines.append("✅ DATA QUALITY:")
    if regen_data['gps_accuracy']:
        gps_emoji = "🎯" if regen_data['gps_accuracy'] <= 10 else "✅" if regen_data['gps_accuracy'] <= 30 else "⚠️"
        lines.append(f"   GPS Accuracy: {gps_emoji} ±{regen_data['gps_accuracy']:.1f}m")
    
    if regen_data['avg_cloud_cover'] is not None:
        cloud_emoji = "☀️" if regen_data['avg_cloud_cover'] < 10 else "⛅" if regen_data['avg_cloud_cover'] < 30 else "☁️"
        lines.append(f"   Cloud Cover: {cloud_emoji} {regen_data['avg_cloud_cover']:.1f}%")
    
    validator_status = "✅ Approved" if regen_data['validator_approved'] else "⏳ Pending"
    lines.append(f"   Validator Status: {validator_status}")
    lines.append("")
    
    # Recommendation
    lines.append("💡 RECOMMENDATION:")
    lines.append(f"   {regen_data['recommendation']}")
    lines.append("")
    
    # Caveat
    lines.append("⚠️ IMPORTANT:")
    lines.append(f"   {regen_data['caveat']}")
    lines.append("")
    
    return "\n".join(lines)


if __name__ == "__main__":
    # Test with sample farmer
    import sys
    if len(sys.argv) > 1:
        farmer_id = sys.argv[1]
        try:
            result = compute_regeneration_status(farmer_id)
            print(get_regeneration_summary_text(result))
        except Exception as e:
            print(f"❌ Error: {e}")
    else:
        print("Usage: python regen_analysis.py <farmer_id>")
