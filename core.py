"""Recipe state and monotonic countdown; independent of GUI and camera."""
import math
import time

class Session:
    def __init__(self, recipes, clock=time.monotonic):
        """Initialize recipe state, undo history and timer state with an injectable clock."""
        self.recipes = recipes
        self.clock = clock
        self.active = True
        self.recipe = None
        self.history = []
        self.remaining = 0
        self.deadline = None
        self.finished = False

    def select(self, recipe):
        """Start a recipe with its first step, base servings and a fresh history."""
        self.recipe = recipe
        self.step = 0
        self.servings = recipe['servings']
        self.ingredients = True
        self.finished = False
        self.history.clear()
        self.deadline = None
        self.remaining = self.duration

    @property
    def duration(self):
        """Return the current step duration, defaulting to 60 seconds."""
        return self.recipe['steps'][self.step].get('seconds', 60)

    def seconds(self):
        """Calculate remaining time from the monotonic deadline instead of counting UI ticks."""
        if self.deadline is not None:
            self.remaining = max(0, math.ceil(self.deadline - self.clock()))
            if self.remaining == 0:
                self.deadline = None
        return self.remaining

    def remember(self):
        """Save the current recipe state before a reversible change."""
        self.history.append((self.step, self.servings, self.ingredients, self.finished))

    def move(self, delta):
        """Navigate within recipe bounds and mark completion after the final step."""
        if self.finished or not self.recipe:
            return False
        target = self.step + delta
        if target < 0 or target > len(self.recipe['steps']):
            return False
        self.remember()
        if target == len(self.recipe['steps']):
            self.finished = True
        else:
            self.step = target
            if self.deadline is None:
                self.remaining = self.duration
        return True

    def toggle_ingredients(self):
        """Save the previous state and toggle ingredient visibility."""
        self.remember()
        self.ingredients = not self.ingredients

    def change_servings(self, delta):
        """Adjust the serving count within its supported bounds and record the change."""
        n = min(20, max(1, self.servings + delta))
        if n != self.servings:
            self.remember()
            self.servings = n

    def undo(self):
        """Restore the last saved recipe state and refresh an idle timer if the step changed."""
        if not self.history:
            return False
        previous = self.step
        self.step, self.servings, self.ingredients, self.finished = self.history.pop()
        if previous != self.step and self.deadline is None:
            self.remaining = self.duration
        return True

    def toggle_timer(self):
        """Pause or resume the countdown by clearing or setting its monotonic deadline."""
        self.seconds()
        if self.deadline is not None:
            self.deadline = None
            return 'Timer paused'
        if self.remaining == 0:
            self.remaining = self.duration
        self.deadline = self.clock() + self.remaining
        return 'Timer started'

    def reset_timer(self):
        """Stop the countdown and restore the current step duration."""
        self.deadline = None
        self.remaining = self.duration

    def ingredient_lines(self):
        """Scale ingredient quantities proportionally to the selected serving count."""
        return [f'{qty*self.servings/self.recipe["servings"]:.3g} {unit} {name}'.replace('  ', ' ') for qty, unit, name in self.recipe['ingredients']]
