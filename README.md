# Hands Full — Touchless Kitchen Assistant

**Leave the screen behind.**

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


## Installation and setup (macOS)

### Requirements

- macOS (primary development and testing platform).
- Python 3.11 (recommended).
- Git.
- A built-in or external webcam for gesture recognition (optional for mouse and keyboard use).
- An internet connection for initial setup and online recipe discovery.

Windows and Linux compatibility has not been verified.

### 1. Install Python and Git

Download Python 3.11 from [python.org](https://www.python.org/downloads/), or use Homebrew:

```sh
brew install python@3.11
```

Verify Python and Git are available:

```sh
python3.11 --version
git --version
```

If Git is not installed, macOS may prompt you to install the Command Line Tools. You can also install them with `xcode-select --install`.

### 2. Clone the repository

Open Terminal and run:

```sh
git clone https://github.com/MiguelBallocanag/HandsFull.git
cd HandsFull
```

If you already cloned or downloaded the repository, navigate to that folder instead.

### 3. Set up and launch Hands Full

From the project directory, run:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python download_model.py
python app.py
```

This creates an isolated Python environment, installs the required dependencies, downloads the official pretrained MediaPipe gesture recognition model, and launches the application.

## Using Hands Full

1. Launch the application using the instructions above.
2. Click **Start camera** and allow webcam access if prompted.
3. Open the gesture guide to learn and practice the available gestures.
4. Browse the built-in recipes or search for recipes online.
5. Select a recipe and use gestures to navigate instructions, view ingredients, and control timers.

The camera remains off until manually started. The interface can also be used with a mouse and keyboard if a webcam is unavailable.

## Running Hands Full again

After completing the initial setup, open Terminal, navigate to your HandsFull folder, and run:

```sh
source .venv/bin/activate
python app.py
```

You do not need to reinstall the dependencies or download the model every time you launch the application.

## Updating Hands Full

From your existing HandsFull folder, run:

```sh
git switch main
git pull --ff-only origin main
source .venv/bin/activate
python -m pip install -r requirements.txt
python download_model.py
python app.py
```

If you have made local source code changes, commit or stash them before updating.

## Online and offline recipes

Hands Full integrates [TheMealDB](https://www.themealdb.com/) to provide online recipe discovery alongside the four locally stored sample recipes. Online search and remote recipe images require an internet connection. Local recipes and gesture recognition remain available offline after initial setup.

When an original serving size is unavailable, the application supports manual serving-size configuration or batch-size adjustment instead of assuming a serving count. Ingredient quantities that cannot be reliably interpreted may not scale automatically.

## Technology stack

| Technology | Purpose |
| --- | --- |
| Python | Application logic |
| PySide6 | Desktop graphical user interface |
| OpenCV | Webcam capture and image processing |
| MediaPipe | Hand tracking and gesture recognition |
| JSON | Local recipe storage |
| TheMealDB API | Online recipe discovery |
| unittest | Automated testing |

## Code structure

- `app.py`: PySide6 interface, screen transitions, command dispatch, timer UI and webcam preview.
- `core.py`: recipe/session state, history/undo, serving scaling, monotonic countdown.
- `gestures.py`: debouncing, pose holds, swipe detection and cooldown.
- `camera.py`: webcam worker thread and MediaPipe inference.
- `recipes.json`: four sample recipes and per-step timer durations (default 60 seconds when omitted).
- `download_model.py`: downloads the official pretrained model to the project folder.
- `mealdb.py`: TheMealDB recipe parsing and conversion.
- `mealdb_http.py`: HTTP requests for online recipe data and images.
- `mealdb_qt.py`: Qt integration for online recipe requests.
- `requirements.txt`: Python dependencies.
- `assets/`: application and recipe image assets.
- `screencaps/`: demonstration screenshots and preview.
- `test_core.py`: deterministic tests of state and gesture filtering.
- `test_mealdb.py`: online recipe parsing tests.
- `test_mealdb_http.py`: HTTP transport tests.

## Testing

From the project directory, activate the virtual environment and run the automated tests:

```sh
source .venv/bin/activate
python -m unittest -v
```

The automated tests cover application logic and do not replace manual testing of the webcam, gestures, and graphical interface.

## macOS troubleshooting

**Python or dependencies missing:** Verify Python 3.11 is installed, activate `.venv`, and rerun `python -m pip install -r requirements.txt`.

**Camera not working:** Open System Settings > Privacy & Security > Camera and allow camera access for the terminal or IDE used to launch Hands Full. Restart the terminal or IDE if necessary and close other applications using the webcam. Mouse and keyboard controls remain available.

**Gesture recognition model missing:** Run `python download_model.py` from the project directory with an active internet connection.

**Online recipes not loading:** Check the internet connection and retry the search. Built-in recipes remain accessible offline.

**Qt startup failure:** Run the following command from the activated project environment for additional diagnostic output:

```sh
QT_DEBUG_PLUGINS=1 python -X faulthandler app.py
```

Keep the virtual environment in the project directory where it was created. Do not transfer an existing virtual environment between computers; create a new one instead.

## Authors

- Miguel Ballocanag
- Bella Picasso-Kennedy

University of Nevada, Reno — CS 420: Human-Computer Interaction, Fall 2026.

---

**Hands Full — Leave the screen behind.**
