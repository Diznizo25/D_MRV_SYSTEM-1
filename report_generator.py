"""
Professional Regeneration Analysis Report Generator
for Rise Up Resilience DMRV System
"""

from datetime import datetime
import json
from typing import Dict, Any, Optional


def calculate_confidence_score(ndvi_change: float, soil_change: float) -> int:
    """
    Calculate confidence score based on NDVI and soil moisture changes.
    
    Formula:
    - Base: 60%
    - +15% if NDVI increased
    - +15% if Soil Moisture increased
    - +10% if NDVI increased by >0.05
    
    Returns: confidence score (0-100)
    """
    confidence = 60
    
    if ndvi_change > 0:
        confidence += 15
    
    if soil_change > 0:
        confidence += 15
    
    if ndvi_change > 0.05:
        confidence += 10
    
    return min(confidence, 100)


def calculate_regen_index(ndvi_change: float, soil_change: float) -> float:
    """
    Calculate Regeneration Index.
    
    Formula: RegenIndex = (ΔNDVI * 0.7) + (ΔSoilMoisture * 0.3)
    
    Returns: normalized score (0-1 scale)
    """
    regen_index = (ndvi_change * 0.7) + (soil_change * 0.3)
    return max(0.0, min(1.0, regen_index))


def get_regeneration_stage(regen_index: float) -> str:
    """
    Determine regeneration stage based on index.
    
    Red = <0.3 (Degraded)
    Orange = 0.3–0.6 (Early Recovery)
    Green = >0.6 (Verified Regeneration)
    """
    if regen_index < 0.3:
        return "Degraded"
    elif regen_index < 0.6:
        return "Early Recovery"
    else:
        return "Verified Regeneration"


def generate_html_report(data: Dict[str, Any]) -> str:
    """
    Generate a professional HTML report that can be printed to PDF.
    
    Args:
        data: Dictionary containing:
            - submission_id
            - farmer_id
            - job_id
            - latitude, longitude
            - timestamp
            - ndvi_current
            - ndvi_previous (optional)
            - soil_moisture_before
            - soil_moisture_after
            - soil_regen_score
            - validator_name
            - validated_at
            - analysis_run_at
            - stage
            - soil_variable
    """
    
    # Extract data
    farmer_id = data.get('farmer_id', 'N/A')
    job_id = data.get('job_id', 'N/A')
    submission_id = data.get('submission_id', 'N/A')
    lat = data.get('latitude', 0.0)
    lon = data.get('longitude', 0.0)
    timestamp = data.get('timestamp', '')
    ndvi_current = data.get('ndvi_current', 0.0)
    ndvi_previous = data.get('ndvi_previous', None)
    soil_before = data.get('soil_moisture_before', 0.0)
    soil_after = data.get('soil_moisture_after', 0.0)
    soil_regen = data.get('soil_regen_score', 0.0)
    validator_name = data.get('validator_name', 'N/A')
    
    # NEW: Regeneration analysis data
    confidence_score = data.get('confidence_score')
    regen_index = data.get('regen_index')
    trend_ndvi = data.get('trend_ndvi')
    trend_soil = data.get('trend_soil')
    time_span_days = data.get('time_span_days')
    positive_deltas = data.get('positive_deltas')
    submissions_count = data.get('submissions_count', 1)
    avg_ndvi_change = data.get('avg_ndvi_change')
    avg_soil_change = data.get('avg_soil_change')
    regen_recommendation = data.get('regen_recommendation')
    regen_caveat = data.get('regen_caveat')
    validated_at = data.get('validated_at', '')
    analysis_at = data.get('analysis_run_at', '')
    stage = data.get('stage', 'baseline')
    soil_var = data.get('soil_variable', 'N/A')
    
    # Area-based analysis data
    area_bbox = data.get('area_bbox', None)
    area_hectares = data.get('area_hectares', None)
    
    # Parse bbox if it's a JSON string
    parsed_bbox = None
    if area_bbox:
        try:
            if isinstance(area_bbox, str):
                import json as json_module
                parsed_bbox = json_module.loads(area_bbox)
            else:
                parsed_bbox = area_bbox
        except:
            pass
    
    # Calculate changes
    ndvi_change = ndvi_current - ndvi_previous if ndvi_previous else 0.0
    soil_change = soil_after - soil_before
    
    # Prepare display values
    ndvi_change_display = f"{ndvi_change:+.4f}" if ndvi_previous else "Baseline"
    ndvi_previous_display = f"{ndvi_previous:.4f}" if ndvi_previous else "—"
    
    # Calculate scores
    confidence = calculate_confidence_score(ndvi_change, soil_change)
    regen_index = calculate_regen_index(abs(ndvi_change), abs(soil_change))
    regen_stage = get_regeneration_stage(regen_index)
    
    # Format dates
    try:
        report_date = datetime.now().strftime('%B %d, %Y')
        submission_date = datetime.fromisoformat(timestamp.replace('Z', '+00:00')).strftime('%B %d, %Y')
        validation_date = datetime.fromisoformat(validated_at.replace('Z', '+00:00')).strftime('%B %d, %Y')
        analysis_date = datetime.fromisoformat(analysis_at.replace('Z', '+00:00')).strftime('%B %d, %Y')
    except:
        report_date = datetime.now().strftime('%B %d, %Y')
        submission_date = timestamp
        validation_date = validated_at
        analysis_date = analysis_at
    
    # Generate interpretation
    ndvi_pct = abs(ndvi_change * 100)
    soil_pct = abs(soil_change * 100)
    
    if ndvi_change > 0 and soil_change > 0:
        interpretation = f"The analysis indicates a {ndvi_pct:.1f}% improvement in vegetation health and a {soil_pct:.1f}% increase in soil moisture retention over the evaluation period. The site shows signs of {regen_stage.lower()}."
    elif ndvi_change > 0:
        interpretation = f"The analysis indicates a {ndvi_pct:.1f}% improvement in vegetation health. Soil moisture shows a {soil_pct:.1f}% change. The site shows signs of {regen_stage.lower()}."
    else:
        interpretation = f"The analysis shows baseline measurements with NDVI at {ndvi_current:.3f} and soil moisture at {soil_after:.3f}. This provides a foundation for future monitoring and comparison."
    
    # Recommendations
    if regen_stage == "Verified Regeneration":
        recommendations = "Continue current land management practices. Maintain vegetation cover and monitor seasonal variations. Conduct follow-up analysis after 3-6 months to track continued improvement."
    elif regen_stage == "Early Recovery":
        recommendations = "Encourage continued regenerative practices such as mulching, cover cropping, and reduced tillage. Avoid overgrazing. Retest after significant rainfall events to measure soil response."
    else:
        recommendations = "Implement soil restoration techniques including organic matter addition, erosion control, and vegetation establishment. Monitor closely and reassess in 2-3 months."
    
    # Build HTML report
    html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>DMRV Regeneration Verification Report</title>
    <style>
        @page {{
            size: A4;
            margin: 2cm;
        }}
        
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
        }}
        
        .header {{
            text-align: center;
            border-bottom: 3px solid #2e7d32;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        
        .logo-placeholder {{
            width: 120px;
            height: 120px;
            background: linear-gradient(135deg, #2e7d32 0%, #66bb6a 100%);
            border-radius: 50%;
            margin: 0 auto 20px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-size: 48px;
            font-weight: bold;
        }}
        
        h1 {{
            color: #2e7d32;
            margin: 10px 0;
            font-size: 28px;
        }}
        
        .subtitle {{
            color: #666;
            font-size: 14px;
            margin: 5px 0;
        }}
        
        .report-meta {{
            background: #f5f5f5;
            padding: 15px;
            border-radius: 8px;
            margin: 20px 0;
        }}
        
        .section {{
            margin: 30px 0;
            page-break-inside: avoid;
        }}
        
        h2 {{
            color: #2e7d32;
            border-bottom: 2px solid #2e7d32;
            padding-bottom: 10px;
            margin-top: 30px;
        }}
        
        h3 {{
            color: #558b2f;
            margin-top: 20px;
        }}
        
        .executive-summary {{
            background: #e8f5e9;
            padding: 20px;
            border-radius: 8px;
            border-left: 5px solid #2e7d32;
        }}
        
        .stage-badge {{
            display: inline-block;
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: bold;
            font-size: 16px;
            margin: 10px 0;
        }}
        
        .stage-degraded {{
            background: #ffebee;
            color: #c62828;
        }}
        
        .stage-recovery {{
            background: #fff3e0;
            color: #ef6c00;
        }}
        
        .stage-verified {{
            background: #e8f5e9;
            color: #2e7d32;
        }}
        
        .confidence-score {{
            font-size: 48px;
            font-weight: bold;
            color: #2e7d32;
            text-align: center;
            margin: 20px 0;
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        
        th {{
            background: #2e7d32;
            color: white;
            padding: 12px;
            text-align: left;
            font-weight: 600;
        }}
        
        td {{
            padding: 10px 12px;
            border-bottom: 1px solid #ddd;
        }}
        
        tr:hover {{
            background: #f5f5f5;
        }}
        
        .metric-box {{
            background: white;
            border: 2px solid #2e7d32;
            border-radius: 8px;
            padding: 15px;
            margin: 10px 0;
        }}
        
        .metric-label {{
            color: #666;
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        
        .metric-value {{
            font-size: 32px;
            font-weight: bold;
            color: #2e7d32;
            margin: 5px 0;
        }}
        
        .metric-change {{
            font-size: 18px;
            font-weight: bold;
        }}
        
        .positive-change {{
            color: #2e7d32;
        }}
        
        .negative-change {{
            color: #c62828;
        }}
        
        .data-sources {{
            background: #f5f5f5;
            padding: 15px;
            border-radius: 8px;
            margin: 20px 0;
            font-size: 12px;
        }}
        
        .footer {{
            margin-top: 50px;
            padding-top: 20px;
            border-top: 2px solid #ddd;
            text-align: center;
            color: #666;
            font-size: 12px;
        }}
        
        .disclaimer {{
            background: #fff9c4;
            padding: 15px;
            border-radius: 8px;
            margin: 20px 0;
            font-size: 12px;
            border-left: 4px solid #fbc02d;
        }}
        
        .chart-placeholder {{
            background: linear-gradient(to bottom, #e8f5e9 0%, #ffffff 100%);
            border: 2px solid #2e7d32;
            border-radius: 8px;
            padding: 30px;
            margin: 20px 0;
            text-align: center;
            min-height: 300px;
            display: flex;
            flex-direction: column;
            justify-content: center;
        }}
        
        .print-only {{
            display: none;
        }}
        
        @media print {{
            .no-print {{
                display: none;
            }}
            .print-only {{
                display: block;
            }}
        }}
    </style>
</head>
<body>
    <!-- Title Page -->
    <div class="header">
        <div class="logo-placeholder">🌱</div>
        <h1>Digital MRV Regeneration Verification Report</h1>
        <p class="subtitle"><strong>Rise Up Resilience – DMRV Validator Portal</strong></p>
        <p class="subtitle">Farmer ID: {farmer_id} | Job ID: {job_id}</p>
        <p class="subtitle">Report Generated: {report_date}</p>
    </div>
    
    <div class="report-meta">
        <strong>Submission ID:</strong> {submission_id}<br>
        <strong>Validation Date:</strong> {validation_date}<br>
        <strong>Analysis Date:</strong> {analysis_date}<br>
        <strong>Validator:</strong> {validator_name}
    </div>
    
    <!-- Executive Summary -->
    <div class="section">
        <h2>1. Executive Summary</h2>
        <div class="executive-summary">
            <p><strong>Overall Regeneration Stage:</strong></p>
            <div class="stage-badge stage-{regen_stage.lower().replace(' ', '-')}">{regen_stage.upper()}</div>
            
            <div class="confidence-score">{confidence}%</div>
            <p style="text-align: center; color: #666; margin-top: -10px;">Confidence Score</p>
            
            <p>{interpretation}</p>
        </div>
    </div>
    
    <!-- NEW: Regeneration Trend Analysis Section -->
    {"" if not confidence_score else f'''
    <div class="section" style="background: linear-gradient(to bottom, #f0f4c3 0%, #ffffff 100%); border-left: 5px solid #827717; padding: 20px; margin: 20px 0;">
        <h2 style="color: #827717;">📊 Comprehensive Regeneration Analysis</h2>
        
        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 15px; margin: 20px 0;">
            <div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); text-align: center;">
                <div style="font-size: 32px; font-weight: bold; color: {"#2e7d32" if confidence_score >= 80 else "#f57c00" if confidence_score >= 65 else "#c62828"};">
                    {confidence_score:.1f}%
                </div>
                <div style="font-size: 12px; color: #666; margin-top: 5px;">Confidence Score</div>
                <div style="font-size: 11px; color: #999; margin-top: 3px;">
                    {"🟢 High Confidence" if confidence_score >= 80 else "🟡 Moderate" if confidence_score >= 65 else "🔴 Low"}
                </div>
            </div>
            
            <div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); text-align: center;">
                <div style="font-size: 32px; font-weight: bold; color: #1976d2;">
                    {regen_index:.3f}
                </div>
                <div style="font-size: 12px; color: #666; margin-top: 5px;">Regeneration Index</div>
                <div style="font-size: 11px; color: #999; margin-top: 3px;">Scale: 0 (none) to 1 (excellent)</div>
            </div>
            
            <div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); text-align: center;">
                <div style="font-size: 32px; font-weight: bold; color: #6a1b9a;">
                    {submissions_count}
                </div>
                <div style="font-size: 12px; color: #666; margin-top: 5px;">Total Submissions</div>
                <div style="font-size: 11px; color: #999; margin-top: 3px;">Over {time_span_days} days ({time_span_days//30} months)</div>
            </div>
        </div>
        
        <h3 style="color: #827717; margin-top: 25px;">Trend Analysis</h3>
        <div style="background: white; padding: 15px; border-radius: 8px; margin: 10px 0;">
            <table style="width: 100%; border-collapse: collapse;">
                <thead>
                    <tr style="background: #f5f5f5;">
                        <th style="padding: 10px; text-align: left; border-bottom: 2px solid #ddd;">Metric</th>
                        <th style="padding: 10px; text-align: center; border-bottom: 2px solid #ddd;">Average Change</th>
                        <th style="padding: 10px; text-align: center; border-bottom: 2px solid #ddd;">Trend Slope</th>
                        <th style="padding: 10px; text-align: center; border-bottom: 2px solid #ddd;">Status</th>
                    </tr>
                </thead>
                <tbody>
                    {"" if not avg_ndvi_change else f'''
                    <tr>
                        <td style="padding: 10px; border-bottom: 1px solid #eee;"><strong>NDVI (Vegetation)</strong></td>
                        <td style="padding: 10px; text-align: center; border-bottom: 1px solid #eee; color: {"#2e7d32" if avg_ndvi_change > 0 else "#c62828"};">
                            {avg_ndvi_change:+.4f}
                        </td>
                        <td style="padding: 10px; text-align: center; border-bottom: 1px solid #eee;">
                            {"" if not trend_ndvi else f'''{trend_ndvi:+.6f}/day'''}
                        </td>
                        <td style="padding: 10px; text-align: center; border-bottom: 1px solid #eee;">
                            {"↗️ Improving" if avg_ndvi_change > 0 else "↘️ Declining"}
                        </td>
                    </tr>
                    '''}
                    {"" if not avg_soil_change else f'''
                    <tr>
                        <td style="padding: 10px; border-bottom: 1px solid #eee;"><strong>Soil Moisture</strong></td>
                        <td style="padding: 10px; text-align: center; border-bottom: 1px solid #eee; color: {"#2e7d32" if avg_soil_change > 0 else "#c62828"};">
                            {avg_soil_change:+.4f} m³/m³
                        </td>
                        <td style="padding: 10px; text-align: center; border-bottom: 1px solid #eee;">
                            {"" if not trend_soil else f'''{trend_soil:+.6f}/day'''}
                        </td>
                        <td style="padding: 10px; text-align: center; border-bottom: 1px solid #eee;">
                            {"↗️ Improving" if avg_soil_change > 0 else "↘️ Declining"}
                        </td>
                    </tr>
                    '''}
                    <tr>
                        <td style="padding: 10px;"><strong>Consistency</strong></td>
                        <td colspan="2" style="padding: 10px; text-align: center;">
                            {positive_deltas} consecutive positive improvements
                        </td>
                        <td style="padding: 10px; text-align: center;">
                            {"✅ Consistent" if positive_deltas >= 2 else "⏳ Variable"}
                        </td>
                    </tr>
                </tbody>
            </table>
        </div>
        
        {"" if not regen_recommendation else f'''
        <h3 style="color: #827717; margin-top: 25px;">💡 Regeneration Recommendation</h3>
        <div style="background: #fffde7; padding: 15px; border-radius: 8px; border-left: 4px solid #f9a825;">
            <p style="margin: 0;">{regen_recommendation}</p>
        </div>
        '''}
        
        {"" if not regen_caveat else f'''
        <div style="background: #fff3e0; padding: 15px; border-radius: 8px; margin-top: 15px; border-left: 4px solid #f57c00;">
            <p style="margin: 0; font-size: 13px;"><strong>⚠️ Important:</strong> {regen_caveat}</p>
        </div>
        '''}
    </div>
    '''}
    
    <!-- Scientific Analysis -->
    <div class="section">
        <h2>2. Scientific Analysis</h2>
        
        <h3>Regeneration Index</h3>
        <div class="metric-box">
            <div class="metric-label">Composite Regeneration Index</div>
            <div class="metric-value">{regen_index:.3f}</div>
            <p style="margin: 5px 0; font-size: 12px; color: #666;">
                Formula: RegenIndex = (ΔNDVI × 0.7) + (ΔSoil Moisture × 0.3)
            </p>
        </div>
        
        <h3>NDVI Analysis (Vegetation Health)</h3>
        <p>
            <strong>Normalized Difference Vegetation Index (NDVI)</strong> measures vegetation vitality 
            using satellite imagery from ESA Sentinel-2. Values range from -1 to +1, where higher values 
            indicate healthier, denser vegetation.
            {"<br><strong>Analysis Coverage:</strong> Area-averaged over " + f"{area_hectares}" + " hectares for improved accuracy." if area_hectares else ""}
        </p>
        <div class="metric-box">
            <div class="metric-label">Current NDVI</div>
            <div class="metric-value">{ndvi_current:.4f}</div>
            {f'<p class="metric-change {"positive-change" if ndvi_change >= 0 else "negative-change"}">Change: {ndvi_change:+.4f} ({ndvi_change*100:+.1f}%)</p>' if ndvi_previous else '<p style="color: #666;">Baseline measurement established</p>'}
        </div>
        <p>
            <strong>Interpretation:</strong> {"An increase in NDVI indicates improved vegetation cover and plant health, suggesting successful regeneration practices." if ndvi_change > 0 else "Current NDVI value of " + f"{ndvi_current:.3f}" + " establishes a baseline for future comparison." if not ndvi_previous else "NDVI shows baseline conditions."}
        </p>
        
        <h3>Soil Moisture Analysis (Water Retention)</h3>
        <p>
            <strong>Soil moisture</strong> at 0-1cm depth indicates the land's water retention capacity. 
            Higher soil moisture supports plant growth and indicates improved soil structure and organic matter content.
        </p>
        <div class="metric-box">
            <div class="metric-label">Soil Moisture Change</div>
            <div class="metric-value">{soil_after:.4f}</div>
            <p class="metric-change {"positive-change" if soil_change >= 0 else "negative-change"}">
                Before: {soil_before:.4f} → After: {soil_after:.4f} 
                (Change: {soil_change:+.4f})
            </p>
        </div>
        <p>
            <strong>Interpretation:</strong> {"Increased soil moisture retention indicates improved soil health and water management, critical for regeneration." if soil_change > 0 else "Soil moisture levels provide baseline data for tracking water retention improvements over time."}
        </p>
    </div>
    
    <!-- Visual Trends -->
    <div class="section">
        <h2>3. Visual Trends</h2>
        <div class="chart-placeholder">
            <h3 style="color: #2e7d32; margin-top: 0;">Regeneration Metrics Over Time</h3>
            <div style="margin: 30px 0;">
                <div style="display: inline-block; margin: 0 20px;">
                    <div style="width: 100px; height: 100px; border-radius: 50%; background: #2e7d32; display: flex; align-items: center; justify-content: center; color: white; font-size: 24px; font-weight: bold; margin: 0 auto;">
                        {ndvi_current:.2f}
                    </div>
                    <p style="margin: 10px 0; font-weight: bold;">NDVI</p>
                </div>
                <div style="display: inline-block; margin: 0 20px;">
                    <div style="width: 100px; height: 100px; border-radius: 50%; background: #1976d2; display: flex; align-items: center; justify-content: center; color: white; font-size: 24px; font-weight: bold; margin: 0 auto;">
                        {soil_after:.2f}
                    </div>
                    <p style="margin: 10px 0; font-weight: bold;">Soil Moisture</p>
                </div>
            </div>
            <p style="color: #666; font-size: 14px; margin-top: 20px;">
                <span style="display: inline-block; width: 20px; height: 3px; background: #c62828; margin-right: 5px;"></span> Degraded (&lt;0.3) &nbsp;
                <span style="display: inline-block; width: 20px; height: 3px; background: #ef6c00; margin-right: 5px;"></span> Early Recovery (0.3-0.6) &nbsp;
                <span style="display: inline-block; width: 20px; height: 3px; background: #2e7d32; margin-right: 5px;"></span> Verified Regeneration (&gt;0.6)
            </p>
            <p style="font-style: italic; color: #666; margin-top: 20px;">
                "Vegetation and soil moisture trends indicate {regen_stage.lower()} of land health."
            </p>
        </div>
    </div>
    
    <!-- Field and Verification Details -->
    <div class="section">
        <h2>4. Field and Verification Details</h2>
        <table>
            <tr>
                <th>Parameter</th>
                <th>Value</th>
            </tr>
            <tr>
                <td><strong>Farmer ID</strong></td>
                <td>{farmer_id}</td>
            </tr>
            <tr>
                <td><strong>GPS Coordinates</strong></td>
                <td>{lat:.6f}, {lon:.6f}</td>
            </tr>
            {"" if not area_hectares else f'''<tr>
                <td><strong>📐 Area Under Regeneration</strong></td>
                <td>{area_hectares} hectares (~{int(area_hectares * 10000**0.5)}m × {int(area_hectares * 10000**0.5)}m)</td>
            </tr>
            <tr>
                <td><strong>Analysis Type</strong></td>
                <td>{"Area-based (averaged over bounding box)" if area_hectares else "Point-based (single location)"}</td>
            </tr>'''}
            <tr>
                <td><strong>Submission Date</strong></td>
                <td>{submission_date}</td>
            </tr>
            <tr>
                <td><strong>Validator Name</strong></td>
                <td>{validator_name}</td>
            </tr>
            <tr>
                <td><strong>Validation Date</strong></td>
                <td>{validation_date}</td>
            </tr>
            <tr>
                <td><strong>Analysis Date</strong></td>
                <td>{analysis_date}</td>
            </tr>
            <tr>
                <td><strong>System Stage</strong></td>
                <td>{stage}</td>
            </tr>
        </table>
        
        <div class="data-sources">
            <p><strong>🛰️ Verified Scientific Data Sources:</strong></p>
            <ul style="margin: 10px 0; padding-left: 20px;">
                <li><strong>NDVI Data:</strong> Sentinel Hub API - European Space Agency Sentinel-2 Satellite Imagery</li>
                <li><strong>Soil Moisture Data:</strong> Open-Meteo ERA5 - ECMWF Weather Reanalysis Model</li>
                <li><strong>Soil Variable:</strong> {soil_var}</li>
                <li><strong>GPS Location:</strong> Device geolocation with high accuracy</li>
            </ul>
        </div>
    </div>
    
    <!-- Summary Table -->
    <div class="section">
        <h2>5. Summary Table</h2>
        <table>
            <thead>
                <tr>
                    <th>Parameter</th>
                    <th>Before</th>
                    <th>After</th>
                    <th>Change</th>
                    <th>Interpretation</th>
                </tr>
            </thead>
            <tbody>
                <tr>
                    <td><strong>NDVI</strong></td>
                    <td>{ndvi_previous_display}</td>
                    <td>{ndvi_current:.4f}</td>
                    <td class="{"positive-change" if ndvi_change >= 0 else "negative-change"}">{ndvi_change_display}</td>
                    <td>Vegetation vitality</td>
                </tr>
                <tr>
                    <td><strong>Soil Moisture</strong></td>
                    <td>{soil_before:.4f}</td>
                    <td>{soil_after:.4f}</td>
                    <td class="{"positive-change" if soil_change >= 0 else "negative-change"}">{soil_change:+.4f}</td>
                    <td>Soil water retention</td>
                </tr>
                <tr>
                    <td><strong>Regen Score</strong></td>
                    <td>—</td>
                    <td>{soil_regen:.4f}</td>
                    <td>—</td>
                    <td>Composite indicator</td>
                </tr>
                <tr>
                    <td><strong>Regen Index</strong></td>
                    <td>—</td>
                    <td>{regen_index:.3f}</td>
                    <td>—</td>
                    <td>Overall regeneration</td>
                </tr>
            </tbody>
        </table>
    </div>
    
    <!-- Final Interpretation -->
    <div class="section">
        <h2>6. Final Interpretation & Recommendations</h2>
        
        <h3>Findings</h3>
        <p>{interpretation}</p>
        
        <h3>Recommendations</h3>
        <p>{recommendations}</p>
        
        <div class="disclaimer">
            <strong>⚠️ Note:</strong> This report is based on remote sensing data and requires field validation for 
            carbon credit certification. Results are indicative of land regeneration trends and should be 
            interpreted within the context of local environmental conditions and seasonal variations.
        </div>
    </div>
    
    <!-- Footer -->
    <div class="footer">
        <p><strong>Generated by Rise Up Resilience DMRV System</strong></p>
        <p>Digital Monitoring, Reporting, and Verification Platform</p>
        <p>Report Date: {report_date}</p>
        <p style="margin-top: 20px; font-size: 10px;">
            This report contains verified scientific data from Sentinel Hub (ESA) and Open-Meteo (ECMWF).<br>
            For questions or verification, contact the validator at {validator_name}.
        </p>
    </div>
    
    <div class="no-print" style="margin-top: 30px; text-align: center;">
        <button onclick="window.print()" style="background: #1976d2; color: white; border: none; padding: 15px 30px; border-radius: 8px; font-size: 16px; cursor: pointer; margin-right: 10px;">
            � Save as PDF
        </button>
        <p style="color: #666; font-size: 14px; margin-top: 10px;">
            Tip: In the print dialog, select "Save as PDF" or "Microsoft Print to PDF" as the destination
        </p>
    </div>
    
    <script>
        // Auto-focus on save as PDF when print dialog opens
        document.addEventListener('DOMContentLoaded', function() {{
            // Optional: Uncomment to auto-open print dialog on page load
            // setTimeout(() => window.print(), 500);
        }});
    </script>
</body>
</html>
    """
    
    return html
