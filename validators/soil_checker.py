import os
import requests
from datetime import datetime, timedelta

REAL_SOIL = os.environ.get('REAL_SOIL', '0') == '1'


def get_soil_regeneration(lat: float, lon: float, ndvi_change: float = 0.0, timeout=10):
    """Fetch soil moisture from Open-Meteo and compute a regeneration score.

    Returns dict with soil_moisture_before, soil_moisture_after, soil_regen_score, provider
    or None on failure.
    """
    if not REAL_SOIL:
        return None
    if lat is None or lon is None:
        return None

    try:
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=soil_moisture_0_7cm,soil_moisture_7_28cm"
        resp = requests.get(url, timeout=timeout)
        if resp.status_code != 200:
            return None
        j = resp.json()
        hourly = j.get('hourly', {})
        times = hourly.get('time', [])
        sm07 = hourly.get('soil_moisture_0_7cm', [])
        if not times or not sm07:
            return None

        # take before = earliest recent, after = latest recent
        soil_before = float(sm07[0])
        soil_after = float(sm07[-1])

        regen_score = max(0.0, min(1.0, (soil_after - soil_before + ndvi_change * 0.5)))

        return {
            'soil_moisture_before': round(soil_before, 3),
            'soil_moisture_after': round(soil_after, 3),
            'soil_regen_score': round(regen_score, 3),
            'provider': 'OpenMeteo'
        }
    except Exception:
        return None
