"""Camera worker: webcam frames stay local; only preview and commands reach UI."""
import time
import sys
import os
from pathlib import Path
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage
from gestures import GestureGate

class Camera(QThread):
    frame = Signal(QImage)
    command = Signal(str)
    status = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        # Called by Window.start_camera on the main GUI thread, not run().
        # Preserve Qt's plugin paths in case an imported package changes them.
        keys = ('QT_PLUGIN_PATH', 'QT_QPA_PLATFORM_PLUGIN_PATH')
        saved = {key: os.environ.get(key) for key in keys}
        try:
            import cv2
            import mediapipe as mp
            self.cv2 = cv2
            self.mp = mp
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def run(self):
        """Capture frames and run gesture inference in a worker thread to keep the interface responsive."""
        cap = recognizer = None
        cv2, mp = self.cv2, self.mp
        try:
            path = Path(__file__).parent / 'gesture_recognizer.task'
            if not path.exists():
                raise FileNotFoundError('Run python download_model.py first')
            options = mp.tasks.vision.GestureRecognizerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),
                running_mode=mp.tasks.vision.RunningMode.VIDEO, num_hands=1)
            recognizer = mp.tasks.vision.GestureRecognizer.create_from_options(options)
            # Use the backend verified by the standalone macOS camera test.
            cap = (cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
                   if sys.platform == 'darwin' else cv2.VideoCapture(0))
            if not cap.isOpened():
                raise RuntimeError('Camera unavailable; check camera permissions')
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            gate = GestureGate()
            last_ms = -1
            previous_status = ''
            while not self.isInterruptionRequested():
                ok, frame = cap.read()
                if not ok:
                    raise RuntimeError('Could not read webcam frame')
                rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                now = time.monotonic()
                last_ms = max(last_ms + 1, int(now*1000))
                result = recognizer.recognize_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), last_ms)
                pose, x, y = None, None, None
                if result.hand_landmarks:
                    hand = result.hand_landmarks[0]
                    x = sum(hand[i].x for i in (0,5,9,13,17))/5
                    y = sum(hand[i].y for i in (0,5,9,13,17))/5
                    if result.gestures and result.gestures[0]:
                        candidate = result.gestures[0][0]
                        # Moving a pointing hand can lower pose confidence.
                        threshold = {'Pointing_Up': .45, 'Open_Palm': .55}.get(
                            candidate.category_name, .65)
                        if candidate.score >= threshold:
                            pose = candidate.category_name
                if x is None:
                    status = 'Show your hand to the camera'
                elif pose and pose not in ('None', 'Unknown'):
                    status = 'Detected: ' + pose.replace('_', ' ')
                else:
                    status = 'Hand in view — no clear pose'
                if status != previous_status:
                    self.status.emit(status)
                    previous_status = status
                command = gate.update(pose,x,y,now)
                if command:
                    self.command.emit(command)
                h,w,_ = rgb.shape
                self.frame.emit(QImage(rgb.data,w,h,rgb.strides[0],QImage.Format.Format_RGB888).copy())
                self.msleep(20)
        except Exception as exc:
            self.status.emit(f'Camera: {exc}')
        finally:
            if cap is not None: cap.release()
            if recognizer is not None: recognizer.close()
