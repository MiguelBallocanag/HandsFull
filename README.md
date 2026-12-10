# Hands Full — Team 05 prototype

A Python/PySide6 desktop cooking assistant using local JSON recipes, OpenCV webcam capture, and Google's pretrained MediaPipe Gesture Recognizer. No account or server required.

## Video Demonstration

[![Hands Full Video Demonstration](https://img.youtube.com/vi/Q5IAAszp8rw/maxresdefault.jpg)](https://youtu.be/Q5IAAszp8rw)

Click the thumbnail above to watch the Hands Full prototype demonstration.

## Run on macOS (Python 3.11 recommended)

From Terminal, open this folder (in VS Code: File > Open Folder, then Terminal > New Terminal): 

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python download_model.py
python app.py
```

If Python 3.11 is missing, install it from https://www.python.org/downloads/ or use Homebrew (`brew install python@3.11`). Allow camera access for your terminal or IDE in System Settings > Privacy & Security > Camera. Click Start camera inside the application. The camera remains off until requested. The model download and pip install require internet; the application itself runs locally. If the camera fails, the interface can still be tested with the mouse and keyboard.

## macOS troubleshooting

Keep the virtual environment in the project folder where it was created. If the application cannot access the webcam, check System Settings > Privacy & Security > Camera. For a Qt startup failure, run `QT_DEBUG_PLUGINS=1 python -X faulthandler app.py` from the activated project environment. Run the logic tests with `python -m unittest -v`.

## Gestures

- Swipe right/left with your index finger pointing up: move the recipe highlight or cooking step.
- Thumbs up: select a recipe, start/pause/resume a timer, or restart after completion.
- Peace sign: show/hide ingredients.
- Closed fist: undo a navigation/serving/ingredient action, or reset the timer if the most recent relevant action was a timer command.
- Hold an open palm relatively still for about 0.65 seconds: pause/resume gesture commands. Camera tracking remains active so it can recognize the activation gesture.
- Hold static poses for ~0.5 seconds and release each pose before repeating. Swipes use landmark motion in the mirrored preview, with a 10% horizontal displacement threshold and a one-second window. The pointing pose uses a lower confidence threshold and tolerates short unclassified frames. Keep your hand in frame.

## Code structure

- `app.py`: PySide6 interface, screen transitions, command dispatch, timer UI and webcam preview.
- `core.py`: recipe/session state, history/undo, serving scaling, monotonic countdown.
- `gestures.py`: debouncing, pose holds, swipe detection and cooldown.
- `camera.py`: webcam worker thread and MediaPipe inference.
- `recipes.json`: four sample recipes and per-step timer durations (default 60 seconds when omitted).
- `download_model.py`: downloads the official pretrained model to the project folder.
- `test_core.py`: deterministic tests of state and gesture filtering.

Run tests with `python -m unittest -v`.

## Prototype scope and caveats

The prototype includes functionality for FR01–FR13. FR14 local search works in the interface; FR15 includes a gesture guide with a practice mode; FR16 is a placeholder for additional timers (one timer is functional in the code). FR17–FR21 are future work. The interface is an approximation of P3 rather than a pixel-perfect recreation. The recipe data are sample content. Fist behavior uses the most recent action type to disambiguate undo versus timer reset. Gesture recognition performance may vary with lighting, hand position, and webcam configuration. The automated tests cover application logic only; webcam inference and full GUI behavior depend on the target computer and camera setup.
