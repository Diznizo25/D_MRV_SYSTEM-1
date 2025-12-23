try:
    import exifread
except Exception:
    exifread = None

try:
    # For video metadata extraction
    from hachoir.parser import createParser
    from hachoir.metadata import extractMetadata
except Exception:
    createParser = None
    extractMetadata = None


def extract_gps_and_time(image_file):
    """Extract GPS latitude/longitude and original timestamp from an image file-like object.

    Returns a dict with keys: latitude, longitude, timestamp. Values may be None.
    This function is defensive: if exifread is not installed or tags missing, returns None values.
    """
    image_file.seek(0)

    if exifread is None:
        return {"latitude": None, "longitude": None, "timestamp": None}

    try:
        tags = exifread.process_file(image_file)
    except Exception:
        return {"latitude": None, "longitude": None, "timestamp": None}

    gps_lat = gps_lon = None
    date_time = tags.get("EXIF DateTimeOriginal")

    def _convert(value):
        try:
            d = float(value.values[0].num) / float(value.values[0].den)
            m = float(value.values[1].num) / float(value.values[1].den)
            s = float(value.values[2].num) / float(value.values[2].den)
            return d + (m / 60.0) + (s / 3600.0)
        except Exception:
            return None

    try:
        if "GPS GPSLatitude" in tags and "GPS GPSLongitude" in tags:
            gps_lat = _convert(tags["GPS GPSLatitude"])
            gps_lon = _convert(tags["GPS GPSLongitude"])
    except Exception:
        gps_lat = gps_lon = None

    return {
        "latitude": gps_lat,
        "longitude": gps_lon,
        "timestamp": str(date_time) if date_time else None,
    }


def extract_video_gps(video_path: str):
    """
    Extract GPS coordinates from video file metadata.
    
    Video GPS metadata is typically stored in different formats depending on the device:
    - Android/iOS: GPS location stored in video container metadata
    - Some devices: Requires hachoir library for metadata extraction
    
    Args:
        video_path: Path to the video file
    
    Returns:
        dict with keys: latitude, longitude, timestamp
        Values are None if extraction fails or GPS data not found
    
    Note: This function is defensive and returns None values if:
    - Required libraries are not installed
    - Video file is corrupted or unsupported format
    - GPS metadata is not present in the video
    """
    result = {"latitude": None, "longitude": None, "timestamp": None}
    
    # Method 1: Try hachoir for video metadata extraction
    if createParser and extractMetadata:
        try:
            parser = createParser(video_path)
            if parser:
                metadata = extractMetadata(parser)
                if metadata:
                    # Try to extract GPS from various common metadata fields
                    for line in metadata.exportPlaintext():
                        line_lower = line.lower()
                        # Look for GPS coordinates in metadata text
                        if 'latitude' in line_lower or 'gps' in line_lower:
                            # Parse GPS coordinates if found
                            # Format varies by device, so this is a best-effort approach
                            pass  # GPS parsing from plaintext is unreliable
                    
                    # Try direct GPS attribute access (some formats)
                    if hasattr(metadata, 'get'):
                        lat = metadata.get('latitude')
                        lon = metadata.get('longitude')
                        if lat and lon:
                            result['latitude'] = float(lat)
                            result['longitude'] = float(lon)
        except Exception as e:
            # Silently fail - this is expected for videos without GPS
            pass
    
    # Method 2: Try exifread on the video file (works for some formats)
    if result['latitude'] is None and exifread:
        try:
            with open(video_path, 'rb') as f:
                tags = exifread.process_file(f)
                
                def _convert_gps(value):
                    try:
                        d = float(value.values[0].num) / float(value.values[0].den)
                        m = float(value.values[1].num) / float(value.values[1].den)
                        s = float(value.values[2].num) / float(value.values[2].den)
                        return d + (m / 60.0) + (s / 3600.0)
                    except Exception:
                        return None
                
                if "GPS GPSLatitude" in tags and "GPS GPSLongitude" in tags:
                    lat = _convert_gps(tags["GPS GPSLatitude"])
                    lon = _convert_gps(tags["GPS GPSLongitude"])
                    if lat and lon:
                        result['latitude'] = lat
                        result['longitude'] = lon
                
                if "EXIF DateTimeOriginal" in tags:
                    result['timestamp'] = str(tags["EXIF DateTimeOriginal"])
        except Exception:
            # Silently fail - this is expected for many video formats
            pass
    
    return result
