"""
Curated, high-resolution network image URLs for workouts, plans, categories,
and gym equipment so every seeded entity renders a crisp, relevant photo.
"""

# Verified Unsplash fitness photography URLs (public CDN, fast & reliable)
WORKOUT_IMAGE_BY_KEYWORD = [
    # Chest
    (('bench press', 'chest press', 'pec', 'push-up', 'push up', 'pushup', 'chest fly', 'incline press'),
     'https://images.unsplash.com/photo-1571019614242-c5c5dee9f50b?auto=format&fit=crop&w=900&q=80'),
    # Shoulders
    (('shoulder press', 'arnold', 'overhead press', 'military press', 'lateral raise', 'front raise', 'upright row', 'delt', 'rotator'),
     'https://images.unsplash.com/photo-1581009146145-b5ef050c2e1e?auto=format&fit=crop&w=900&q=80'),
    # Back & Pull-ups / Rows / Lat Pulldown
    (('pull-up', 'pull up', 'pullup', 'chin-up', 'lat pulldown', 'pulldown'),
     'https://images.unsplash.com/photo-1598971639058-fab3c3109a00?auto=format&fit=crop&w=900&q=80'),
    (('row', 'rhomboid', 'lat', 'back'),
     'https://images.unsplash.com/photo-1603287681836-b174ce5074c2?auto=format&fit=crop&w=900&q=80'),
    # Biceps
    (('bicep', 'curl', 'hammer'),
     'https://images.unsplash.com/photo-1583454110551-21f2fa2afe61?auto=format&fit=crop&w=900&q=80'),
    # Triceps & Dips
    (('tricep', 'dip', 'pushdown', 'skullcrusher', 'extension'),
     'https://images.unsplash.com/photo-1530822847156-5df684ec5ee1?auto=format&fit=crop&w=900&q=80'),
    # Squats & Quads
    (('squat', 'leg press', 'leg extension', 'quad'),
     'https://images.unsplash.com/photo-1574680096145-d05b474e2155?auto=format&fit=crop&w=900&q=80'),
    # Lunges & Split Squats
    (('lunge', 'step-up', 'step up', 'split squat'),
     'https://images.unsplash.com/photo-1434682881908-b43d0467b798?auto=format&fit=crop&w=900&q=80'),
    # Deadlifts, Hamstrings & Glutes
    (('deadlift', 'hamstring', 'glute', 'hip thrust', 'hip lift', 'bridge', 'leg curl'),
     'https://images.unsplash.com/photo-1517838277536-f5f99be501cd?auto=format&fit=crop&w=900&q=80'),
    # Calves
    (('calf', 'calves', 'gastrocnemius', 'soleus'),
     'https://images.unsplash.com/photo-1517836357463-d25dfeac3438?auto=format&fit=crop&w=900&q=80'),
    # Planks
    (('plank',),
     'https://images.unsplash.com/photo-1566241142559-40e1dab266c6?auto=format&fit=crop&w=900&q=80'),
    # Crunches, Sit-ups, Abs, Core, Superman
    (('crunch', 'sit-up', 'sit up', 'heel touch', 'oblique', 'abdominal', 'superman', 'back raise', 'core', 'russian twist', 'cable chop'),
     'https://images.unsplash.com/photo-1571019613454-1cb2f99b2d8b?auto=format&fit=crop&w=900&q=80'),
    # Cardio & Mobility
    (('run', 'treadmill', 'cardio', 'jump', 'burpee', 'hiit', 'cycle', 'bike'),
     'https://images.unsplash.com/photo-1538805060514-97d9cc17730c?auto=format&fit=crop&w=900&q=80'),
    (('yoga', 'stretch', 'mobility', 'warm'),
     'https://images.unsplash.com/photo-1544367567-0f2fcb009e0b?auto=format&fit=crop&w=900&q=80'),
]

BODY_REGION_DEFAULT_IMAGES = {
    'upper_body': 'https://images.unsplash.com/photo-1581009146145-b5ef050c2e1e?auto=format&fit=crop&w=900&q=80',
    'lower_body': 'https://images.unsplash.com/photo-1574680096145-d05b474e2155?auto=format&fit=crop&w=900&q=80',
    'core': 'https://images.unsplash.com/photo-1566241142559-40e1dab266c6?auto=format&fit=crop&w=900&q=80',
}

PLAN_LOCATION_IMAGES = {
    'gym': 'https://images.unsplash.com/photo-1534438327276-14e5300c3a48?auto=format&fit=crop&w=1000&q=80',
    'home': 'https://images.unsplash.com/photo-1518611012118-696072aa579a?auto=format&fit=crop&w=1000&q=80',
}

EQUIPMENT_NETWORK_IMAGES = {
    'barbell': 'https://images.unsplash.com/photo-1534367507873-d2d7e24c797f?auto=format&fit=crop&w=900&q=80',
    'dumbbell': 'https://images.unsplash.com/photo-1583454110551-21f2fa2afe61?auto=format&fit=crop&w=900&q=80',
    'cable': 'https://images.unsplash.com/photo-1540497077202-7c8a3999166f?auto=format&fit=crop&w=900&q=80',
    'machine': 'https://images.unsplash.com/photo-1576678927484-cc907957088c?auto=format&fit=crop&w=900&q=80',
    'chest press': 'https://images.unsplash.com/photo-1571019614242-c5c5dee9f50b?auto=format&fit=crop&w=900&q=80',
    'lat pull': 'https://images.unsplash.com/photo-1598971639058-fab3c3109a00?auto=format&fit=crop&w=900&q=80',
    'leg press': 'https://images.unsplash.com/photo-1574680096145-d05b474e2155?auto=format&fit=crop&w=900&q=80',
    'leg extension': 'https://images.unsplash.com/photo-1574680096145-d05b474e2155?auto=format&fit=crop&w=900&q=80',
    'pull': 'https://images.unsplash.com/photo-1598971639058-fab3c3109a00?auto=format&fit=crop&w=900&q=80',
    'bodyweight': 'https://images.unsplash.com/photo-1518611012118-696072aa579a?auto=format&fit=crop&w=900&q=80',
}


def pick_workout_network_image(title: str = '', muscle_group: str = '', body_region: str = '') -> str:
    haystack = f'{title} {muscle_group}'.lower()
    for keywords, url in WORKOUT_IMAGE_BY_KEYWORD:
        if any(kw in haystack for kw in keywords):
            return url
    region = (body_region or '').lower()
    return BODY_REGION_DEFAULT_IMAGES.get(region, BODY_REGION_DEFAULT_IMAGES['upper_body'])


def pick_plan_network_image(title: str = '', location: str = 'gym') -> str:
    loc = (location or 'gym').lower()
    if loc == 'home' or 'home' in (title or '').lower():
        return PLAN_LOCATION_IMAGES['home']
    return PLAN_LOCATION_IMAGES['gym']


def pick_category_network_image(name: str = '', body_region: str = '') -> str:
    return pick_workout_network_image(name, name, body_region)


def pick_equipment_network_image(title: str = '') -> str:
    low = (title or '').lower()
    for key, url in EQUIPMENT_NETWORK_IMAGES.items():
        if key in low:
            return url
    return EQUIPMENT_NETWORK_IMAGES['barbell']
