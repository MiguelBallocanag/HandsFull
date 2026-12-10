import json
import unittest
from pathlib import Path
from core import Session
from gestures import GestureGate

class RecipeTests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.s=Session(json.loads((Path(__file__).parent/'recipes.json').read_text()),lambda:self.now)
        self.s.select(self.s.recipes[0])
    def test_first_step_and_ingredients(self):
        # A new recipe shows its first step and ingredients and cannot move backward.
        self.assertEqual(self.s.step,0); self.assertTrue(self.s.ingredients)
        self.assertFalse(self.s.move(-1))
    def test_navigation_and_completion(self):
        # Forward navigation reaches completion, and undo restores the last step.
        for _ in range(4): self.assertTrue(self.s.move(1))
        self.assertTrue(self.s.finished)
        self.assertTrue(self.s.undo()); self.assertFalse(self.s.finished); self.assertEqual(self.s.step,3)
    def test_servings_and_undo(self):
        # Serving changes rescale ingredients and can be undone.
        self.s.change_servings(2); self.assertIn('510 g spaghetti or linguine',self.s.ingredient_lines()); self.s.undo(); self.assertEqual(self.s.servings,4)
    def test_ingredients_and_undo(self):
        # Ingredient visibility can be toggled and restored.
        self.s.toggle_ingredients(); self.assertFalse(self.s.ingredients); self.s.undo(); self.assertTrue(self.s.ingredients)
    def test_timer_pause_resume_expire_reset(self):
        # A simulated clock verifies pause, resume, expiration and reset without real-time waits.
        self.s.move(1); self.s.toggle_timer(); self.now=10; self.assertEqual(self.s.seconds(),470)
        self.s.toggle_timer(); self.now=100; self.assertEqual(self.s.seconds(),470)
        self.s.toggle_timer(); self.now=570; self.assertEqual(self.s.seconds(),0); self.assertIsNone(self.s.deadline)
        self.s.reset_timer(); self.assertEqual(self.s.seconds(),480)

class GestureTests(unittest.TestCase):
    def test_hold_latch_and_release(self):
        # A held pose fires once and must be released before repeating.
        g=GestureGate(); self.assertIsNone(g.update('Thumb_Up',.5,.5,0)); self.assertEqual(g.update('Thumb_Up',.5,.5,.6),'confirm'); self.assertIsNone(g.update('Thumb_Up',.5,.5,1.6)); g.update(None,None,None,2); g.update('Thumb_Up',.5,.5,2.1); self.assertEqual(g.update('Thumb_Up',.5,.5,2.7),'confirm')
    def test_swipe(self):
        # A rightward pointing swipe produces one next command.
        g=GestureGate(); g.update('Pointing_Up',.3,.5,0); self.assertEqual(g.update('Pointing_Up',.42,.5,.2),'next'); self.assertIsNone(g.update('Pointing_Up',.8,.5,.4))
    def test_toggle_hold(self):
        # A sufficiently long open-palm hold toggles gesture controls.
        g=GestureGate(); g.update('Open_Palm',.5,.5,0); g.update('Open_Palm',.51,.5,.3); self.assertEqual(g.update('Open_Palm',.5,.5,.66),'toggle')
    def test_left_swipe(self):
        # A leftward pointing swipe produces a previous command.
        g=GestureGate(); g.update('Pointing_Up',.7,.5,0); self.assertEqual(g.update('Pointing_Up',.58,.5,.2),'previous')

    def test_open_palm_motion_does_not_navigate(self):
        # Moving an open palm must not navigate; holding it still can toggle gestures.
        g = GestureGate()
        g.update('Open_Palm', .3, .5, 0)
        self.assertIsNone(g.update('Open_Palm', .6, .5, .2))
        self.assertIsNone(g.update('Open_Palm', .6, .5, .7))
        self.assertEqual(g.update('Open_Palm', .6, .5, .86), 'toggle')

    def test_pointing_grace(self):
        # A brief unclassified frame with a visible hand does not cancel a swipe.
        g = GestureGate()
        g.update('Pointing_Up', .3, .5, 0)
        g.update(None, .34, .5, .1)
        self.assertEqual(g.update('Pointing_Up', .42, .52, .2), 'next')

    def test_vertical_motion_does_not_navigate(self):
        # Predominantly vertical hand movement must not count as a swipe.
        g = GestureGate()
        g.update('Pointing_Up', .3, .3, 0)
        self.assertIsNone(g.update('Pointing_Up', .42, .5, .2))

    def test_missing_hand_resets_swipe(self):
        # Losing sight of the hand resets the accumulated swipe movement.
        g = GestureGate()
        g.update('Pointing_Up', .3, .5, 0)
        g.update(None, None, None, .1)
        self.assertIsNone(g.update('Pointing_Up', .6, .5, .2))

    def test_slow_swipe_and_release(self):
        # A gradual swipe can trigger, and release allows a new swipe in the opposite direction.
        g = GestureGate()
        for i in range(4):
            self.assertIsNone(g.update('Pointing_Up', .30 + .02*i, .5, .2*i))
        self.assertEqual(g.update('Pointing_Up', .42, .5, .8), 'next')
        g.update(None, None, None, 1)
        g.update('Pointing_Up', .7, .5, 1.5)
        self.assertEqual(g.update('Pointing_Up', .58, .5, 1.7), 'previous')

    def test_palm_grace_and_latch(self):
        # Brief uncertain frames preserve a palm hold, but a confirmed pose and release are required to repeat.
        g = GestureGate()
        g.update('Open_Palm', .5, .5, 0)
        g.update('Open_Palm', .58, .5, .5)
        self.assertIsNone(g.update(None, .58, .5, .66))
        self.assertEqual(g.update('Open_Palm', .59, .5, .68), 'toggle')
        self.assertIsNone(g.update(None, .59, .5, .8))
        self.assertIsNone(g.update('Open_Palm', .59, .5, .9))
        self.assertIsNone(g.update('Open_Palm', .59, .5, 1.6))
        g.update(None, None, None, 1.7)
        g.update('Open_Palm', .5, .5, 1.8)
        self.assertEqual(g.update('Open_Palm', .5, .5, 2.46), 'toggle')

    def test_palm_missing_hand_resets_hold(self):
        # Losing sight of the hand restarts the open-palm hold interval.
        g = GestureGate()
        g.update('Open_Palm', .5, .5, 0)
        g.update(None, None, None, .5)
        self.assertIsNone(g.update('Open_Palm', .5, .5, .7))
        self.assertEqual(g.update('Open_Palm', .5, .5, 1.36), 'toggle')

if __name__=='__main__': unittest.main()
