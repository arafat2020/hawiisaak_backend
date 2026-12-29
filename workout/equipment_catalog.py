"""Equipment as it appears in VA.json, and how scan results map onto it."""

# VA.json equipment value -> (title, group shown as the category, description)
EQUIPMENT = {
    'barbell': ('Barbell', 'Free Weights', 'A long bar loaded with weight plates, held in both hands.'),
    'dumbbell': ('Dumbbell', 'Free Weights', 'Hand-held weights, used one at a time or in pairs.'),
    'kettlebell': ('Kettlebell', 'Free Weights', 'A cast weight with a handle on top, for swings, presses and carries.'),
    'weighted': ('Weighted', 'Free Weights', 'Exercises that add load with a plate, vest or belt.'),
    'cable': ('Cable', 'Cables', 'An adjustable pulley stack that keeps tension through the whole movement.'),
    'leverage machine': ('Leverage Machine', 'Machines', 'A plate-loaded or selectorised machine that moves on a fixed lever path.'),
    'smith machine': ('Smith Machine', 'Machines', 'A barbell that slides on fixed vertical guide rails.'),
    'sled machine': ('Sled Machine', 'Machines', 'A weighted carriage on rails, such as a leg press or hack squat.'),
    'body weight': ('Bodyweight', 'Bodyweight', 'No equipment needed beyond your own body, a bar or a bench.'),
}

GROUP_BY_TITLE = {title: group for title, group, _ in EQUIPMENT.values()}

# Words a scan may report -> catalog title. First match wins, so specific names come first.
SCAN_ALIASES = (
    ('smith', 'Smith Machine'),
    ('leg press', 'Sled Machine'), ('hack squat', 'Sled Machine'), ('sled', 'Sled Machine'),
    ('cable', 'Cable'), ('pulley', 'Cable'),
    ('kettlebell', 'Kettlebell'), ('dumbbell', 'Dumbbell'),
    ('barbell', 'Barbell'), ('ez bar', 'Barbell'), ('trap bar', 'Barbell'),
    ('pull up', 'Bodyweight'), ('pull-up', 'Bodyweight'), ('dip bar', 'Bodyweight'), ('bodyweight', 'Bodyweight'),
    ('chest press', 'Leverage Machine'), ('lat pull', 'Leverage Machine'), ('leg extension', 'Leverage Machine'),
    ('leg curl', 'Leverage Machine'), ('machine', 'Leverage Machine'),
)


def scan_alias(name: str):
    """Catalog title for a detected equipment name, or None."""
    low = (name or '').lower()
    return next((title for key, title in SCAN_ALIASES if key in low), None)
