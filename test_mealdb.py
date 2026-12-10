"""Tests for the online recipe adapter; no internet or camera required."""
import unittest
from urllib.parse import parse_qs, urlsplit
from core import Session
from mealdb import meal_to_recipe, parse_results, search_url, scale_measure, step_heading, detect_original_servings


MEAL = {'idMeal': '12345', 'strMeal': 'Sample soup',
        'strIngredient1': 'Onion', 'strMeasure1': '1/2',
        'strIngredient2': 'Salt', 'strMeasure2': 'to taste',
        'strIngredient3': None, 'strMeasure3': '',
        'strIngredient4': 'Water', 'strMeasure4': None,
        'strInstructions': 'Chop the onion.\r\n\r\nSimmer until tender.',
        'strMealThumb': 'https://www.themealdb.com/images/media/meals/sample.jpg',
        'strCategory': 'Soup', 'strArea': 'British'}


class MealDBTests(unittest.TestCase):
    def test_original_measures(self):
        r = meal_to_recipe(MEAL)
        self.assertEqual(r['ingredient_texts'], ['1/2 Onion', 'to taste Salt', 'Water'])
        self.assertEqual(r['source_url'], 'https://www.themealdb.com/meal/12345')

    def test_instruction_order(self):
        r = meal_to_recipe(MEAL)
        self.assertEqual([s['text'] for s in r['steps']], ['Chop the onion.', 'Simmer until tender.'])
        self.assertTrue(all(s['seconds'] == 60 for s in r['steps']))
        self.assertEqual([s['title'] for s in r['steps']], ['Chop the onion', 'Simmer until tender'])

    def test_contextual_step_headings(self):
        # Headings come from the source action, not an invented instruction.
        examples = [
            ('1. Chop the onion.', 'Chop the onion'),
            ('STEP 2: In a large bowl, whisk the eggs.', 'Whisk the eggs'),
            ('Heat the olive oil in a large saucepan over medium heat for several minutes.', 'Heat the olive oil'),
            ('Bake for 20 minutes.', 'Bake for 20 minutes'),
            ('The mixture should be smooth and glossy.', 'Sample soup'),
            ('Serve.', 'Serve the dish'),
        ]
        for instruction, expected in examples:
            with self.subTest(instruction=instruction):
                self.assertEqual(step_heading(instruction, 'Sample soup'), expected)

    def test_online_recipe_works_in_session(self):
        r = meal_to_recipe(MEAL)
        s = Session([])
        s.select(r)
        s.change_servings(2)
        self.assertEqual(s.ingredient_lines(), ['1 Onion', 'to taste Salt', 'Water'])
        self.assertEqual(s.servings, 2)
        self.assertTrue(s.undo())
        self.assertEqual(s.ingredient_lines(), r['ingredient_texts'])
        self.assertEqual(s.servings, 1)
        self.assertTrue(s.move(1))
        self.assertTrue(s.undo())
        self.assertEqual(s.step, 0)
        self.assertTrue(s.move(1))
        self.assertTrue(s.move(1))
        self.assertTrue(s.finished)

    def test_scaled_measurements(self):
        for measure, factor, expected in [
            ('200g', 2, '400g'), ('1 1/2 cups', 2, '3 cups'),
            ('½ tsp', 0.5, '1/4 tsp'), ('1½ tbsp', 2, '3 tbsp'),
            ('1-2 cloves', 2, '2-4 cloves'), ('0.5 kg', 2, '1 kg'),
            ('to taste', 2, 'to taste'), ('1 x 400g tin', 2, '1 x 400g tin'),
            ('1/0 cup', 2, '1/0 cup'), ('½ tsp', 1, '½ tsp'),
        ]:
            with self.subTest(measure=measure):
                self.assertEqual(scale_measure(measure, factor), expected)

    def test_batch_bounds_and_restart(self):
        s = Session([])
        r = meal_to_recipe(MEAL)
        s.select(r)
        s.change_servings(-1)
        s.change_servings(-1)
        self.assertEqual(s.servings, 0.5)
        self.assertEqual(s.ingredient_lines()[0], '1/4 Onion')
        s.change_servings(100)
        self.assertEqual(s.servings, 10)
        s.select(r)
        self.assertEqual(s.servings, 1)

    def test_detect_explicit_serving_count(self):
        # Recognize explicit recipe metadata, not unrelated cooking quantities.
        for text, expected in [
            ('Serves 4. Cook the rice.', 4), ('Servings: 3\nChop onions.', 3),
            ('Cook rice. Makes 6 servings.', 6), ('Yield: 8 servings', 8),
            ('Serves 4.\n1. Chop onions.', 4), ('Serves 4 people', 4),
            ('Chop 4 onions. Cook 20 minutes.', None),
            ('Serves 4-6', None), ('Serves 4 to 6', None),
            ('Serves 4 or 6', None), ('Serves 2.5', None), ('Serves 2,5', None),
            ('Serves 0', None), ('Serves 101', None),
            ('Serves 4. Makes 6 servings.', None), ('Serves 4. Makes 4 servings.', 4),
        ]:
            with self.subTest(text=text):
                self.assertEqual(detect_original_servings(text), expected)

    def test_detected_servings_scale_exactly(self):
        # A recipe serving three starts at original amounts; four servings scale by 4/3.
        r = meal_to_recipe(dict(MEAL, strInstructions='Serves 3.\nChop the onion.'))
        self.assertEqual(r['original_servings'], 3)
        s = Session([])
        s.select(r)
        self.assertFalse(s.batch_mode)
        self.assertEqual(s.servings, 3)
        self.assertEqual(s.ingredient_lines(), r['ingredient_texts'])
        s.change_servings(1)
        self.assertEqual(s.servings, 4)
        self.assertEqual(s.ingredient_lines()[0], '2/3 Onion')
        self.assertTrue(s.undo())
        self.assertEqual(s.servings, 3)

    def test_manual_original_servings_and_clear_are_undoable(self):
        # Switching modes restores original amounts and keeps prior state in undo history.
        s = Session([])
        r = meal_to_recipe(MEAL)
        s.select(r)
        s.change_servings(2)
        self.assertEqual(s.servings, 2)
        self.assertTrue(s.set_original_servings(4))
        self.assertEqual(s.servings, 4)
        self.assertFalse(s.batch_mode)
        self.assertEqual(s.ingredient_lines(), r['ingredient_texts'])
        s.change_servings(4)
        self.assertEqual(s.ingredient_lines()[0], '1 Onion')
        self.assertTrue(s.set_original_servings(None))
        self.assertTrue(s.batch_mode)
        self.assertEqual(s.servings, 1)
        s.undo()
        self.assertEqual((s.original_servings, s.servings), (4, 8))
        s.undo()
        s.undo()
        self.assertEqual((s.original_servings, s.servings), (None, 2))
        self.assertTrue(s.batch_mode)
        self.assertIsNone(r['original_servings'])

    def test_invalid_manual_servings_and_local_recipe(self):
        # Reject invalid counts and protect the fixed serving counts of local recipes.
        s = Session([])
        s.select(meal_to_recipe(MEAL))
        for value in (0, -1, 101, 2.5, '4', True):
            self.assertFalse(s.set_original_servings(value))
        self.assertTrue(s.batch_mode)
        self.assertEqual(s.history, [])
        local = {'servings': 4, 'steps': [{'seconds': 60}], 'ingredients': [(100, 'g', 'Rice')]}
        s.select(local)
        self.assertFalse(s.set_original_servings(2))
        self.assertEqual(s.serving_bounds, (1, 20))
        s.change_servings(2)
        self.assertEqual(s.ingredient_lines(), ['150 g Rice'])

    def test_empty_and_duplicate_results(self):
        self.assertEqual(parse_results({'meals': None}), [])
        self.assertEqual(len(parse_results({'meals': [MEAL, MEAL, {}, None]})), 1)
        with self.assertRaises(ValueError):
            parse_results({'error': 'unexpected'})

    def test_search_encoding(self):
        self.assertEqual(parse_qs(urlsplit(search_url('fish & chips')).query), {'s': ['fish & chips']})

    def test_untrusted_image_host_ignored(self):
        self.assertEqual(meal_to_recipe(dict(MEAL, strMealThumb='https://example.org/image.png'))['image_url'], '')


if __name__ == '__main__':
    unittest.main()
