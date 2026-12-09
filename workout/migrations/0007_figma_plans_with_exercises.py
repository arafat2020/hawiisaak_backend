from django.db import migrations


def seed_figma_plans_and_exercises(apps, schema_editor):
    Category = apps.get_model('workout', 'Category')
    Workout = apps.get_model('workout', 'Workout')
    WorkoutStep = apps.get_model('workout', 'WorkoutStep')
    WorkoutPlan = apps.get_model('workout', 'WorkoutPlan')
    WorkoutPlanExercise = apps.get_model('workout', 'WorkoutPlanExercise')

    warm_up_cat, _ = Category.objects.get_or_create(name='Warm Up')
    home_cat, _ = Category.objects.get_or_create(name='Home Workout')
    body_warmup_cat, _ = Category.objects.get_or_create(name='Body warm-up')
    yoga_cat, _ = Category.objects.get_or_create(name='Yoga & Mobility')

    # ─────────────────────────────────────────────────────────────────────────
    # 1. Warm-Up Plan 1: Bodyweight Burn / 5 Min Bodyweight Burn
    # ─────────────────────────────────────────────────────────────────────────
    burn_plan = WorkoutPlan.objects.filter(title__icontains='Bodyweight Burn').first()
    if not burn_plan:
        burn_plan = WorkoutPlan.objects.create(
            title='Bodyweight Burn',
            description='A high-intensity bodyweight circuit designed to burn calories and build endurance with zero equipment.',
            total_time_seconds=360,
            estimated_calories=60,
            level='beginner',
            equipment_note='No equipment',
            category=body_warmup_cat,
            is_active=True,
        )
    else:
        burn_plan.category = body_warmup_cat
        burn_plan.equipment_note = 'No equipment'
        burn_plan.estimated_calories = 60
        burn_plan.level = 'beginner'
        burn_plan.total_time_seconds = 360
        burn_plan.save()

    burn_exercises = [
        {
            'order': 1,
            'title': 'Squat Jump',
            'subtitle': 'Legs • Power',
            'description': 'Explode upward from a squat position, landing softly.',
            'time_seconds': 45,
            'target_muscles': ['Legs', 'Power'],
        },
        {
            'order': 2,
            'title': 'Push-Up',
            'subtitle': 'Chest • Triceps',
            'description': 'Lower your chest to the floor keeping body straight, then push back up.',
            'time_seconds': 45,
            'target_muscles': ['Chest', 'Triceps'],
        },
        {
            'order': 3,
            'title': 'Mountain Climber',
            'subtitle': 'Core • Cardio',
            'description': 'Drive knees alternatively toward chest in a push-up position.',
            'time_seconds': 45,
            'target_muscles': ['Core', 'Cardio'],
        },
        {
            'order': 4,
            'title': 'Glute Bridge',
            'subtitle': 'Glutes • Hamstrings',
            'description': 'Squeeze glutes and lift hips upward from floor.',
            'time_seconds': 45,
            'target_muscles': ['Glutes', 'Hamstrings'],
        },
        {
            'order': 5,
            'title': 'Plank Hold',
            'subtitle': 'Core • Abs',
            'description': 'Maintain rigid core line from head to heels.',
            'time_seconds': 45,
            'target_muscles': ['Core', 'Abs'],
        },
    ]
    burn_plan.exercises.all().delete()
    for ex in burn_exercises:
        WorkoutPlanExercise.objects.create(plan=burn_plan, **ex)

    # Also create the alias plan with the exact Figma screen 1 title if distinct
    figma_burn_title = '5 Min Bodyweight Burn: Your Second Strenght Class'
    figma_burn_plan, _ = WorkoutPlan.objects.get_or_create(
        title=figma_burn_title,
        defaults={
            'description': 'A high-intensity bodyweight circuit designed to burn calories and build endurance with zero equipment.',
            'total_time_seconds': 360,
            'estimated_calories': 60,
            'level': 'beginner',
            'equipment_note': 'No equipment',
            'category': warm_up_cat,
            'is_active': True,
        }
    )
    if not figma_burn_plan.exercises.exists():
        for ex in burn_exercises:
            WorkoutPlanExercise.objects.create(plan=figma_burn_plan, **ex)

    # ─────────────────────────────────────────────────────────────────────────
    # 2. Warm-Up Plan 2: 20-Min Yoga Restoreative Class
    # ─────────────────────────────────────────────────────────────────────────
    yoga_title = '20-Min Yoga Restoreative Class'
    yoga_plan, _ = WorkoutPlan.objects.get_or_create(
        title=yoga_title,
        defaults={
            'description': 'A gentle restorative yoga flow focused on slow movement, breath awareness, and total body relaxation.',
            'total_time_seconds': 1320,
            'estimated_calories': 85,
            'level': 'beginner',
            'equipment_note': 'Yoga Mat',
            'category': yoga_cat,
            'is_active': True,
        }
    )
    yoga_plan.total_time_seconds = 1320
    yoga_plan.estimated_calories = 85
    yoga_plan.level = 'beginner'
    yoga_plan.equipment_note = 'Yoga Mat'
    yoga_plan.category = yoga_cat
    yoga_plan.save()

    yoga_exercises = [
        {
            'order': 1,
            'title': "Child's Pose",
            'subtitle': 'Back • Hips',
            'description': 'Kneel and reach arms forward to gently lengthen the spine and relax hips.',
            'time_seconds': 60,
            'target_muscles': ['Back', 'Hips'],
        },
        {
            'order': 2,
            'title': 'Cat-Cow Stretch',
            'subtitle': 'Spine • Core',
            'description': 'Alternate between arching and rounding your back with deep breathing.',
            'time_seconds': 60,
            'target_muscles': ['Spine', 'Core'],
        },
        {
            'order': 3,
            'title': 'Downward-Facing Dog',
            'subtitle': 'Hamstrings • Calves',
            'description': 'Press hands into the floor and lift hips upward forming an inverted V.',
            'time_seconds': 60,
            'target_muscles': ['Hamstrings', 'Calves'],
        },
        {
            'order': 4,
            'title': 'Warrior II',
            'subtitle': 'Legs • Balance',
            'description': 'Step one foot forward with arms extended parallel to the floor, holding strong.',
            'time_seconds': 45,
            'target_muscles': ['Legs', 'Balance'],
        },
        {
            'order': 5,
            'title': 'Cobra Pose',
            'subtitle': 'Chest • Lower Back',
            'description': 'Lie face down and gently press chest upward to open the front body.',
            'time_seconds': 45,
            'target_muscles': ['Chest', 'Lower Back'],
        },
        {
            'order': 6,
            'title': 'Pigeon Pose',
            'subtitle': 'Hips • Glutes',
            'description': 'Bring one knee forward and extend opposite leg back to deeply stretch hips.',
            'time_seconds': 60,
            'target_muscles': ['Hips', 'Glutes'],
        },
        {
            'order': 7,
            'title': 'Seated Forward Fold',
            'subtitle': 'Hamstrings • Spine',
            'description': 'Sit tall with legs straight and fold torso forward toward toes.',
            'time_seconds': 60,
            'target_muscles': ['Hamstrings', 'Spine'],
        },
        {
            'order': 8,
            'title': 'Savasana',
            'subtitle': 'Full Body • Relaxation',
            'description': 'Lie flat on your back, release all tension, and focus on slow natural breathing.',
            'time_seconds': 120,
            'target_muscles': ['Full Body', 'Relaxation'],
        },
    ]
    yoga_plan.exercises.all().delete()
    for ex in yoga_exercises:
        WorkoutPlanExercise.objects.create(plan=yoga_plan, **ex)

    # ─────────────────────────────────────────────────────────────────────────
    # 3. Perfect For Home Plan 1: 5 sets squats for increase leg strength.
    # ─────────────────────────────────────────────────────────────────────────
    squats_title = '5 sets squats for increase leg strength.'
    squats_plan, _ = WorkoutPlan.objects.get_or_create(
        title=squats_title,
        defaults={
            'description': 'Targeted bodyweight squat progression to build lower-body endurance, quad strength, and knee stability at home.',
            'total_time_seconds': 900,
            'estimated_calories': 110,
            'level': 'beginner',
            'equipment_note': 'No equipment',
            'category': home_cat,
            'is_active': True,
        }
    )
    squats_plan.total_time_seconds = 900
    squats_plan.estimated_calories = 110
    squats_plan.level = 'beginner'
    squats_plan.equipment_note = 'No equipment'
    squats_plan.category = home_cat
    squats_plan.save()

    squats_exercises = [
        {
            'order': 1,
            'title': 'Bodyweight Air Squats',
            'subtitle': 'Quads • Glutes',
            'description': 'Lower hips back and down with chest tall, driving through heels.',
            'time_seconds': 45,
            'target_muscles': ['Quads', 'Glutes'],
        },
        {
            'order': 2,
            'title': 'Sumo Squats',
            'subtitle': 'Inner Thighs • Glutes',
            'description': 'Take a wide stance with toes turned outward and sink into hips.',
            'time_seconds': 45,
            'target_muscles': ['Inner Thighs', 'Glutes'],
        },
        {
            'order': 3,
            'title': 'Squat Pulse',
            'subtitle': 'Quads • Burnout',
            'description': 'Stay at the bottom half of the squat range and perform continuous mini pulses.',
            'time_seconds': 30,
            'target_muscles': ['Quads', 'Burnout'],
        },
        {
            'order': 4,
            'title': 'Isometric Squat Hold',
            'subtitle': 'Quads • Core',
            'description': 'Hold stationary at 90 degrees knee bend maintaining deep core tension.',
            'time_seconds': 30,
            'target_muscles': ['Quads', 'Core'],
        },
        {
            'order': 5,
            'title': 'Jump Squats',
            'subtitle': 'Legs • Power',
            'description': 'Explosive jump from squat position, absorbing landing with soft knees.',
            'time_seconds': 30,
            'target_muscles': ['Legs', 'Power'],
        },
    ]
    squats_plan.exercises.all().delete()
    for ex in squats_exercises:
        WorkoutPlanExercise.objects.create(plan=squats_plan, **ex)

    # ─────────────────────────────────────────────────────────────────────────
    # 4. Perfect For Home Plan 2: 5 min morning mobility for lose body.
    # ─────────────────────────────────────────────────────────────────────────
    mobility_title = '5 min morning mobility for lose body.'
    mobility_plan, _ = WorkoutPlan.objects.get_or_create(
        title=mobility_title,
        defaults={
            'description': 'A fast, energizing dynamic stretching sequence to relieve morning stiffness and awaken the entire kinetic chain.',
            'total_time_seconds': 360,
            'estimated_calories': 45,
            'level': 'beginner',
            'equipment_note': 'No equipment',
            'category': home_cat,
            'is_active': True,
        }
    )
    mobility_plan.total_time_seconds = 360
    mobility_plan.estimated_calories = 45
    mobility_plan.level = 'beginner'
    mobility_plan.equipment_note = 'No equipment'
    mobility_plan.category = home_cat
    mobility_plan.save()

    mobility_exercises = [
        {
            'order': 1,
            'title': 'Arm Circles & Overhead Reach',
            'subtitle': 'Shoulders • Upper Back',
            'description': 'Rotate shoulders through full circles, then reach tall overhead.',
            'time_seconds': 45,
            'target_muscles': ['Shoulders', 'Upper Back'],
        },
        {
            'order': 2,
            'title': 'Dynamic Hip Openers',
            'subtitle': 'Hips • Groin',
            'description': 'Step wide and shift weight side to side to loosen tight hip flexors.',
            'time_seconds': 45,
            'target_muscles': ['Hips', 'Groin'],
        },
        {
            'order': 3,
            'title': 'Standing Forward Bend to Reach',
            'subtitle': 'Hamstrings • Spine',
            'description': 'Bend forward at waist, touch toes, and rise with an expansive chest opener.',
            'time_seconds': 45,
            'target_muscles': ['Hamstrings', 'Spine'],
        },
        {
            'order': 4,
            'title': 'Mountain Climber Tempo',
            'subtitle': 'Core • Cardio',
            'description': 'Drive knees toward chest at a rhythmic, controlled pace.',
            'time_seconds': 45,
            'target_muscles': ['Core', 'Cardio'],
        },
        {
            'order': 5,
            'title': "World's Greatest Stretch",
            'subtitle': 'Full Body • Mobility',
            'description': 'Deep lunge with torso rotation and arm reach to ceiling.',
            'time_seconds': 60,
            'target_muscles': ['Full Body', 'Mobility'],
        },
    ]
    mobility_plan.exercises.all().delete()
    for ex in mobility_exercises:
        WorkoutPlanExercise.objects.create(plan=mobility_plan, **ex)

    # ─────────────────────────────────────────────────────────────────────────
    # Ensure corresponding individual Workout exercise items exist in DB
    # ─────────────────────────────────────────────────────────────────────────
    all_exercise_titles = (
        [e['title'] for e in burn_exercises] +
        [e['title'] for e in yoga_exercises] +
        [e['title'] for e in squats_exercises] +
        [e['title'] for e in mobility_exercises]
    )
    for title in all_exercise_titles:
        w, created = Workout.objects.get_or_create(
            title=title,
            defaults={
                'duration_minutes': 5,
                'level': 'beginner',
                'flag': 'home',
                'category': home_cat,
                'is_active': True,
            }
        )
        if created or not w.steps.exists():
            WorkoutStep.objects.create(workout=w, order=1, description=f'Instructional step for {title}.')


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('workout', '0006_figma_dashboard_workouts_and_plan'),
    ]

    operations = [
        migrations.RunPython(seed_figma_plans_and_exercises, reverse_func),
    ]
