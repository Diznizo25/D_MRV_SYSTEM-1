import os
from app import get_ndvi_for_point, get_soil_moisture

# Use the sample coords from your logs
lat = 0.352158
lon = 37.572155

print('REAL_NDVI:', os.environ.get('REAL_NDVI'))
print('REAL_SOIL:', os.environ.get('REAL_SOIL'))

ndvi = get_ndvi_for_point(lat, lon)
print('NDVI:', ndvi)

soil = get_soil_moisture(lat, lon)
print('SOIL:', soil)
