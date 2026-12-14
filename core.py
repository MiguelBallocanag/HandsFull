"""Recipe state and monotonic countdown; independent of GUI and camera."""
import math
import time
from fractions import Fraction
from mealdb import scale_measure

class Session:
    def __init__(self, recipes, clock=time.monotonic):
        """Initialize recipe state, undo history and timer state with an injectable clock."""
        self.recipes = recipes
        self.clock = clock
        self.active = True
        self.recipe = None
        self.original_servings = None
        self.history = []
        self.remaining = 0
        self.deadline = None
        self.finished = False

    def select(self, recipe):
        """Start a recipe with its first step, base servings and a fresh history."""
        self.recipe = recipe
        self.step = 0
        self.original_servings = (recipe.get('original_servings') if recipe.get('mealdb_id')
                                  else recipe['servings'])
        self.servings = self.original_servings or recipe['servings']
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
        self.history.append((self.step, self.servings, self.ingredients, self.finished, self.original_servings))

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

    @property
    def batch_mode(self):
        """Use batch multipliers only for online recipes with unknown original servings."""
        return bool(self.recipe and self.recipe.get('mealdb_id') and self.original_servings is None)

    @property
    def serving_bounds(self):
        """Return control bounds for batch or actual serving-count mode."""
        if self.batch_mode:
            return 0.5, 10
        return 1, max(20, 2 * self.original_servings) if self.recipe.get('mealdb_id') else 20

    def set_original_servings(self, count):
        """Set or clear the online recipe's base servings; reset amounts to the original batch."""
        if not self.recipe or not self.recipe.get('mealdb_id'):
            return False
        if count is not None and (type(count) is not int or not 1 <= count <= 100):
            return False
        if count == self.original_servings:
            return False
        self.remember()
        self.original_servings = count
        self.servings = count if count is not None else 1
        return True

    def change_servings(self, delta):
        """Adjust batch or serving count within bounds and record the change."""
        low, high = self.serving_bounds
        n = min(high, max(low, self.servings + delta * (0.5 if self.batch_mode else 1)))
        if n != self.servings:
            self.remember()
            self.servings = n

    def undo(self):
        """Restore the last saved recipe state and refresh an idle timer if the step changed."""
        if not self.history:
            return False
        previous = self.step
        self.step, self.servings, self.ingredients, self.finished, self.original_servings = self.history.pop()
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
        if self.recipe.get("mealdb_id"):
            factor = (self.servings if self.batch_mode else Fraction(self.servings, self.original_servings))
            return [" ".join(filter(None, (scale_measure(measure, factor), name)))
                    for measure, name in self.recipe["ingredient_measures"]]
        return [f'{qty*self.servings/self.recipe["servings"]:.3g} {unit} {name}'.replace('  ', ' ') for qty, unit, name in self.recipe['ingredients']]
