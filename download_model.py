"""Download Google's pretrained gesture model if it is not already present."""
from pathlib import Path
from urllib.request import urlretrieve
url = 'https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task'
path = Path(__file__).parent / 'gesture_recognizer.task'
if not path.exists():
    tmp = path.with_suffix('.download')
    urlretrieve(url, tmp)
    tmp.replace(path)
print(path)
