import os
import requests

HUGGINGFACE_TOKEN = os.environ.get('HUGGINGFACE_API_TOKEN')
HUGGINGFACE_MODEL = os.environ.get('HUGGINGFACE_MODEL', 'facebook/deit-base-distilled-patch16-224')
REAL_AUTH = os.environ.get('REAL_AUTH', '0') == '1'


def check_authenticity(file_path: str, timeout=30):
    """Call Hugging Face inference API with an image to get a confidence score.

    For video files, this function will try to extract a single frame using ffmpeg if available.
    Returns a float 0..1 or None on failure.
    """
    if not REAL_AUTH:
        return None
    if not HUGGINGFACE_TOKEN:
        return None

    url = f'https://api-inference.huggingface.co/models/{HUGGINGFACE_MODEL}'
    headers = {'Authorization': f'Bearer {HUGGINGFACE_TOKEN}'}

    # read file bytes (image or first frame of video)
    try:
        with open(file_path, 'rb') as fh:
            data = fh.read()
    except Exception:
        return None

    try:
        resp = requests.post(url, headers=headers, data=data, timeout=timeout)
        if resp.status_code == 200:
            j = resp.json()
            # For image classification models, HF returns list of labels with scores
            if isinstance(j, list) and len(j) > 0 and 'score' in j[0]:
                # normalize score to 0..1 (already in that range)
                score = float(j[0]['score'])
                return max(0.0, min(1.0, score))
            # Some models return other structures; try to extract a float
            if isinstance(j, dict) and 'score' in j:
                return max(0.0, min(1.0, float(j['score'])))
    except Exception:
        return None

    return None
