# Hands Full

Hands Full is a touchless kitchen assistant that allows users
to browse recipes, navigate cooking instructions, and control
timers using hand gestures captured by a standard webcam.

The application supports both locally stored recipes and online
recipe discovery through TheMealDB API.

Hands Full was originally developed for CS 420: Human-Computer
Interaction at the University of Nevada, Reno.

## Video Demonstration

[![Hands Full Demonstration](screencaps/preview.png)](https://youtu.be/Q5IAAszp8rw)

Click the image above to watch the full demonstration.

## Features

### Recipe Discovery
- Online recipe search powered by TheMealDB.
- Offline access to locally stored recipes.
- Recipe images and ingredient checklists.
- Automatically generated cooking step headings.

### Touchless Interaction
- Real-time hand gesture recognition.
- Touchless recipe selection and navigation.
- Gesture-controlled cooking timers.
- Gesture activation and deactivation.
- Interactive gesture guide and practice mode.
- Visual feedback and undo functionality.

### Serving Size Management
- Automatic serving-size detection when available.
- Manual original serving-size configuration.
- Batch-size adjustment for unknown serving counts.
- Automatic ingredient quantity scaling.

### Accessibility and Usability
- Alternative mouse and keyboard controls.
- Large, readable cooking instructions.
- Gesture filtering to reduce accidental commands.
- Real-time webcam preview.

## Gestures

- Swipe right/left with your index finger pointing up: move the recipe highlight or cooking step.
- Thumbs up: select a recipe, start/pause/resume a timer, or restart after completion.
- Peace sign: show/hide ingredients.
- Closed fist: undo a navigation/serving/ingredient action, or reset the timer if the most recent relevant action was a timer command.
- Hold an open palm relatively still for about 0.65 seconds: pause/resume gesture commands. Camera tracking remains active so it can recognize the activation gesture.
- Hold static poses for ~0.5 seconds and release each pose before repeating. Swipes use landmark motion in the mirrored preview, with a 10% horizontal displacement threshold and a one-second window. The pointing pose uses a lower confidence threshold and tolerates short unclassified frames. Keep your hand in frame.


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



## Code structure

- `app.py`: PySide6 interface, screen transitions, command dispatch, timer UI and webcam preview.
- `core.py`: recipe/session state, history/undo, serving scaling, monotonic countdown.
- `gestures.py`: debouncing, pose holds, swipe detection and cooldown.
- `camera.py`: webcam worker thread and MediaPipe inference.
- `recipes.json`: four sample recipes and per-step timer durations (default 60 seconds when omitted).
- `download_model.py`: downloads the official pretrained model to the project folder.
- `test_core.py`: deterministic tests of state and gesture filtering.

Run tests with `python -m unittest -v`.
