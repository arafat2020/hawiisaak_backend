from django.db import migrations


EQUIPMENT_DATA = [
    {
        'title': 'Barbell',
        'description': 'Standard Olympic barbell for heavy compound lifts such as squats, bench presses, and deadlifts.',
        'image': 'equipment/barbell.png',
        'category_name': 'Strength & Weights',
    },
    {
        'title': 'Dumbbell',
        'description': 'Versatile free weight dumbbells for unilateral strength and hypertrophy exercises.',
        'image': 'equipment/dumbbell.png',
        'category_name': 'Dumbbell',
    },
    {
        'title': 'Cable Machine',
        'description': 'Dual adjustable pulley cable station for continuous resistance across various angles.',
        'image': 'equipment/cable_machine.png',
        'category_name': 'Cable',
    },
    {
        'title': 'Chest Press Machine',
        'description': 'Selectorized chest press machine for isolated pectoral, front delt, and tricep training.',
        'image': 'equipment/chest_press.png',
        'category_name': 'Machine',
    },
    {
        'title': 'Lat Pulldown Machine',
        'description': 'Upper body cable machine designed to target the latissimus dorsi and upper back.',
        'image': 'equipment/lat_pulldown_machine.png',
        'category_name': 'Machine',
    },
    {
        'title': 'Leg Extension Machine',
        'description': 'Isolation machine specifically targeting the quadriceps through controlled knee extension.',
        'image': 'equipment/leg_extension.png',
        'category_name': 'Machine',
    },
    {
        'title': 'Leg Press Machine',
        'description': '45-degree sled or selectorized machine for quad, glute, and hamstring development.',
        'image': 'equipment/leg_press.png',
        'category_name': 'Machine',
    },
    {
        'title': 'Pull-Up Bar',
        'description': 'Overhead bar station for bodyweight pull-ups, chin-ups, and hanging core work.',
        'image': 'equipment/rear_pull_up.png',
        'category_name': 'Body Weight',
    },
    {
        'title': 'Reverse Grip Lat Pulldown Machine',
        'description': 'Cable machine equipped for underhand grip pulldowns emphasizing the lower lats and biceps.',
        'image': 'equipment/reverse_grip_lat.png',
        'category_name': 'Machine',
    },
]

WORKOUT_BANNERS = [
    'workouts/banner1.png',
    'workouts/banner2.jpg',
    'workouts/banner3.jpg',
    'workouts/banner4.jpg',
]


def seed_equipment_and_workout_assets(apps, schema_editor):
    Category = apps.get_model('workout', 'Category')
    Equipment = apps.get_model('workout', 'Equipment')
    Workout = apps.get_model('workout', 'Workout')

    eq_lookup = {}
    for eq_info in EQUIPMENT_DATA:
        cat = Category.objects.filter(name=eq_info['category_name']).first()
        eq, created = Equipment.objects.get_or_create(
            title=eq_info['title'],
            defaults={
                'description': eq_info['description'],
                'image': eq_info['image'],
                'category': cat,
            }
        )
        # Always ensure image and description are populated
        if not eq.image:
            eq.image = eq_info['image']
        if not eq.description:
            eq.description = eq_info['description']
        if cat and not eq.category:
            eq.category = cat
        eq.save()
        eq_lookup[eq_info['title'].lower()] = eq

    # Link equipments to Workouts and fill missing workout images
    all_workouts = Workout.objects.all()
    for idx, workout in enumerate(all_workouts):
        title_lower = (workout.title or '').lower()
        muscles_str = ' '.join(workout.target_muscles or []).lower()
        combined = f"{title_lower} {muscles_str}"

        # Associate equipment
        matched_eq = None
        if any(k in combined for k in ['barbell', 'bench press', 'squat', 'deadlift']):
            matched_eq = eq_lookup.get('barbell')
        elif any(k in combined for k in ['dumbbell', 'dumble', 'curl', 'raise', 'flye', 'overhead press', 'arnold']):
            matched_eq = eq_lookup.get('dumbbell')
        elif any(k in combined for k in ['chest press machine', 'chest press']):
            matched_eq = eq_lookup.get('chest press machine')
        elif any(k in combined for k in ['reverse grip lat', 'underhand pulldown']):
            matched_eq = eq_lookup.get('reverse grip lat pulldown machine')
        elif any(k in combined for k in ['lat pulldown', 'lat pull down', 'pulldown']):
            matched_eq = eq_lookup.get('lat pulldown machine')
        elif any(k in combined for k in ['leg extension']):
            matched_eq = eq_lookup.get('leg extension machine')
        elif any(k in combined for k in ['leg press']):
            matched_eq = eq_lookup.get('leg press machine')
        elif any(k in combined for k in ['cable', 'pulley', 'rope pushdown', 'face pull']):
            matched_eq = eq_lookup.get('cable machine')
        elif any(k in combined for k in ['pull up', 'pull-up', 'chin up', 'chin-up', 'hanging']):
            matched_eq = eq_lookup.get('pull-up bar')

        if matched_eq and not workout.equipment.exists():
            workout.equipment.add(matched_eq)

        # Fill image if null
        if not workout.image:
            banner = WORKOUT_BANNERS[idx % len(WORKOUT_BANNERS)]
            workout.image = banner
            workout.save(update_fields=['image'])


class Migration(migrations.Migration):

    dependencies = [
        ('workout', '0012_add_fittrack_category_fields_and_seed'),
    ]

    operations = [
        migrations.RunPython(seed_equipment_and_workout_assets, reverse_code=migrations.RunPython.noop),
    ]

