"""Convert TheMealDB records into Hands Full recipes without inventing quantities."""
import os
import re
from fractions import Fraction
from urllib.parse import quote, urlencode, urlsplit


def search_url(query):
    key = quote(os.environ.get('MEALDB_API_KEY', '1'), safe='')
    return f'https://www.themealdb.com/api/json/v1/{key}/search.php?' + urlencode({'s': query.strip()})


def clean(value):
    return value.strip() if isinstance(value, str) else ''


# Normalize common Unicode fractions while preserving the original text at 1×.
_VULGAR = {'¼': '1/4', '½': '1/2', '¾': '3/4', '⅓': '1/3',
           '⅔': '2/3', '⅛': '1/8', '⅜': '3/8', '⅝': '5/8', '⅞': '7/8',
           '⅕': '1/5', '⅖': '2/5', '⅗': '3/5', '⅘': '4/5', '⅙': '1/6', '⅚': '5/6'}
_NUMBER = r'(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?|\.\d+)'
_MEASURE = re.compile(rf'^({_NUMBER})(?:\s*([-–])\s*({_NUMBER}))?(.*)$')


def _quantity(text):
    parts = text.split()
    return sum((Fraction(part) for part in parts), Fraction(0))


def _format_quantity(value):
    whole, numerator = divmod(value.numerator, value.denominator)
    if not numerator:
        return str(whole)
    fraction = f'{numerator}/{value.denominator}'
    return f'{whole} {fraction}' if whole else fraction


def scale_measure(measure, multiplier):
    """Scale clear leading amounts; leave ambiguous or qualitative measures alone."""
    if multiplier == 1 or not measure:
        return measure
    normalized = measure
    for char, fraction in _VULGAR.items():
        normalized = re.sub(rf'(?<=\d){char}', ' ' + fraction, normalized)
        normalized = normalized.replace(char, fraction)
    normalized = normalized.replace('⁄', '/')
    match = _MEASURE.fullmatch(normalized)
    if not match:
        return measure
    first, separator, second, suffix = match.groups()
    # Do not guess how to scale compound sizes (e.g. 1 x 400g) or malformed amounts.
    if re.search(r'\d|[/+–-]', suffix) or suffix.lstrip().startswith('.'):
        return measure
    try:
        factor = Fraction(str(multiplier))
        amount = _format_quantity(_quantity(first) * factor)
        if second:
            amount += separator + _format_quantity(_quantity(second) * factor)
        return amount + suffix
    except (ValueError, ZeroDivisionError):
        return measure


# Use verbs that describe common cooking actions, not a per-recipe title list.
_ACTION_LABELS = {
    'preheat': 'Preheat the oven', 'heat': 'Heat the pan or ingredients',
    'chop': 'Chop the ingredients', 'dice': 'Dice the ingredients',
    'slice': 'Slice the ingredients', 'mince': 'Mince the ingredients',
    'peel': 'Peel the ingredients', 'cut': 'Cut the ingredients',
    'wash': 'Wash the ingredients', 'rinse': 'Rinse the ingredients',
    'drain': 'Drain the ingredients', 'grate': 'Grate the ingredients',
    'mix': 'Mix the ingredients', 'combine': 'Combine the ingredients',
    'whisk': 'Whisk the ingredients', 'beat': 'Beat the ingredients',
    'blend': 'Blend the ingredients', 'stir': 'Stir the ingredients',
    'fold': 'Fold the ingredients together', 'knead': 'Knead the dough',
    'roll': 'Roll the ingredients', 'marinate': 'Marinate the ingredients',
    'season': 'Season the dish', 'add': 'Add the ingredients',
    'pour': 'Pour the mixture', 'place': 'Arrange the ingredients',
    'put': 'Arrange the ingredients', 'transfer': 'Transfer the ingredients',
    'melt': 'Melt the ingredients', 'fry': 'Fry the ingredients',
    'sauté': 'Sauté the ingredients', 'saute': 'Sauté the ingredients',
    'brown': 'Brown the ingredients', 'cook': 'Cook the ingredients',
    'simmer': 'Simmer the mixture', 'boil': 'Boil the ingredients',
    'bring': 'Bring to temperature', 'bake': 'Bake the dish',
    'roast': 'Roast the ingredients', 'grill': 'Grill the ingredients',
    'broil': 'Broil the dish', 'steam': 'Steam the ingredients',
    'reduce': 'Reduce the mixture', 'cover': 'Cover the dish',
    'remove': 'Remove the ingredients', 'rest': 'Rest the dish',
    'cool': 'Cool the dish', 'chill': 'Chill the dish',
    'refrigerate': 'Refrigerate the dish', 'garnish': 'Garnish the dish',
    'serve': 'Serve the dish', 'prepare': 'Prepare the ingredients',
}
_ACTION = r'(?:' + '|'.join(map(re.escape, _ACTION_LABELS)) + r')'
# Match an action at the beginning, or after introductory wording such as
# "In a large bowl, mix ...". Do not turn arbitrary prose into a command.
_ACTION_START = re.compile(r'(?:^|[,;]\s+)(?:then\s+|next\s+|meanwhile\s+)?(' + _ACTION + r')\b', re.I)
_STEP_PREFIX = re.compile(r'^\s*(?:step\s+\d+\s*[:.)-]?\s*|\d+\s*[.)-]\s*)', re.I)
_CLAUSE_END = re.compile(r'[.!?;,:]|\s+(?:and\s+' + _ACTION + r'\b|then\b)', re.I)
_DETAIL_START = re.compile(r'\s+(?:in|into|over|on|at|for|until|with|using|before|after)\s+', re.I)


def step_heading(instruction, recipe_name):
    """Extract a short action heading; use the recipe name if no clear action exists."""
    text = _STEP_PREFIX.sub('', ' '.join(instruction.split()))
    match = _ACTION_START.search(text)
    if not match:
        return recipe_name
    verb = match.group(1).lower()
    phrase = _CLAUSE_END.split(text[match.start(1):], maxsplit=1)[0].strip()
    # Prefer a short source phrase; remove optional location/time details from
    # longer phrases, but keep the complete instruction in the recipe body.
    if len(phrase) > 48 or len(phrase.split()) > 8:
        phrase = _DETAIL_START.split(phrase, maxsplit=1)[0].strip()
    if (2 <= len(phrase.split()) <= 8 and len(phrase) <= 48
            and not phrase[-1].isdigit() and not re.search(r'\b(?:and|or|to|the|a|an)$', phrase, re.I)):
        return phrase[0].upper() + phrase[1:]
    return _ACTION_LABELS[verb]


# Only trust explicit numeric serving statements, never infer from ingredients.
_SERVING_STATEMENT = re.compile(
    r"(?:^|(?<=[.!?])\s+|[\r\n]+)\s*(?:"
    r"(?:serves|servings)\s*:?\s*(?P<direct>[0-9]+)\b"
    r"|(?:makes|yields?|yield:)\s*:?\s*(?P<yielded>[0-9]+)\s+servings?\b"
    r")", re.I)


def detect_original_servings(instructions):
    """Return a single explicit serving count, or None for missing/ambiguous data."""
    counts = set()
    for match in _SERVING_STATEMENT.finditer(instructions):
        tail = instructions[match.end():]
        # A period ending a sentence is fine; decimals, ranges and alternatives are not.
        if (re.match(r"^[ \t]*[.,]\d", tail)
                or re.match(r"^\s*(?:[-–—/+]|(?:to|or|and)\s+\d|[½¼¾])", tail, re.I)):
            return None
        value = int(match.group('direct') or match.group('yielded'))
        if not 1 <= value <= 100:
            return None
        counts.add(value)
    return next(iter(counts)) if len(counts) == 1 else None


def meal_to_recipe(meal):
    """Keep source instruction wording and measures; only segment the instructions."""
    if not isinstance(meal, dict):
        return None
    name, meal_id = clean(meal.get('strMeal')), clean(meal.get('idMeal'))
    instructions = clean(meal.get('strInstructions'))
    if not name or not meal_id.isdigit() or not instructions:
        return None
    ingredients = []
    measures = []
    for n in range(1, 21):
        ingredient = clean(meal.get(f'strIngredient{n}'))
        measure = clean(meal.get(f'strMeasure{n}'))
        if ingredient:
            ingredients.append(' '.join(filter(None, (measure, ingredient))))
            measures.append((measure, ingredient))
    # Keep numbered lines and paragraphs intact; split long lines at sentence
    # boundaries so they are usable in the existing one-step-at-a-time UI.
    parts = []
    for line in instructions.splitlines():
        line = line.strip()
        if not line:
            continue
        if len(line) > 240:
            parts.extend(re.split(r'(?<=[.!?])\s+(?=[A-Z])', line))
        else:
            parts.append(line)
    steps = [{'title': step_heading(text, name), 'text': text,
              'tip': 'Recipe from TheMealDB. Follow the stated cooking times.',
              'seconds': 60} for text in parts]
    category, area = clean(meal.get('strCategory')), clean(meal.get('strArea'))
    meta = ' · '.join(filter(None, (area, category, 'TheMealDB')))
    thumb = clean(meal.get('strMealThumb'))
    try:
        url = urlsplit(thumb)
        if url.scheme != 'https' or url.hostname not in ('www.themealdb.com', 'themealdb.com'):
            thumb = ''
    except ValueError:
        thumb = ''
    return {'name': name, 'short_name': name, 'meta': meta,
            'description': 'Online recipe from TheMealDB. Original ingredient amounts and instructions are preserved.',
            'mealdb_id': meal_id, 'source_url': f'https://www.themealdb.com/meal/{meal_id}',
            'original_source': clean(meal.get('strSource')),
            'license_notice': clean(meal.get('strCreativeCommonsConfirmed')) or clean(meal.get('strCreativeCommons')),
            'image_url': thumb, 'image': '', 'color': '#dce9b5',
            'servings': 1, 'original_servings': detect_original_servings(instructions),
            'ingredient_texts': ingredients, 'ingredient_measures': measures,
            'ingredients': [], 'steps': steps}


def parse_results(payload):
    """Convert complete name-search results; null meals means no matches."""
    if not isinstance(payload, dict) or 'meals' not in payload:
        raise ValueError('Unexpected recipe response')
    meals = payload['meals']
    if meals is None:
        return []
    if not isinstance(meals, list):
        raise ValueError('Unexpected recipe list')
    results = []
    seen = set()
    for meal in meals:
        recipe = meal_to_recipe(meal)
        if recipe and recipe['mealdb_id'] not in seen:
            seen.add(recipe['mealdb_id'])
            results.append(recipe)
    return results
