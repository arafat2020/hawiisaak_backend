from django.db import migrations


def seed_figma_dashboard_data(apps, schema_editor):
    Category = apps.get_model('workout', 'Category')
    Workout = apps.get_model('workout', 'Workout')
    WorkoutStep = apps.get_model('workout', 'WorkoutStep')
    WorkoutPlan = apps.get_model('workout', 'WorkoutPlan')
    WorkoutPlanExercise = apps.get_model('workout', 'WorkoutPlanExercise')

    warm_up_cat, _ = Category.objects.get_or_create(name='Warm Up')
    home_cat, _ = Category.objects.get_or_create(name='Home Workout')
    body_warmup_cat, _ = Category.objects.get_or_create(name='Body warm-up')

    # 1. Ensure Bodyweight Burn plan matches Screen 2 in Figma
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

    # Re-align exercises to match Screen 2 exactly (5 exercises)
    burn_plan.exercises.all().delete()
    exercises_data = [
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
    for ex in exercises_data:
        WorkoutPlanExercise.objects.create(plan=burn_plan, **ex)

    # 2. Ensure the exact Figma Warm-Up Workouts exist
    w1, _ = Workout.objects.get_or_create(
        title='5 Min Bodyweight Burn: Your Second Strenght Class',
        defaults={
            'duration_minutes': 6,
            'level': 'beginner',
            'flag': 'home',
            'category': warm_up_cat,
            'is_active': True,
        }
    )
    w1.duration_minutes = 6
    w1.level = 'beginner'
    w1.flag = 'home'
    w1.category = warm_up_cat
    w1.save()
    if not w1.steps.exists():
        WorkoutStep.objects.create(workout=w1, order=1, description='A quick warm-up bodyweight session to ignite your metabolism and activate all major muscle groups.')

    w2, _ = Workout.objects.get_or_create(
        title='20-Min Yoga Restoreative Class',
        defaults={
            'duration_minutes': 22,
            'level': 'beginner',
            'flag': 'home',
            'category': warm_up_cat,
            'is_active': True,
        }
    )
    w2.duration_minutes = 22
    w2.level = 'beginner'
    w2.flag = 'home'
    w2.category = warm_up_cat
    w2.save()
    if not w2.steps.exists():
        WorkoutStep.objects.create(workout=w2, order=1, description='Gentle full-body yoga flow to improve flexibility, balance, and post-workout recovery.')

    # 3. Ensure the exact Figma Perfect For Home Workouts exist
    h1, _ = Workout.objects.get_or_create(
        title='5 sets squats for increase leg strength.',
        defaults={
            'duration_minutes': 15,
            'level': 'beginner',
            'flag': 'home',
            'category': home_cat,
            'is_active': True,
        }
    )
    h1.duration_minutes = 15
    h1.level = 'beginner'
    h1.flag = 'home'
    h1.category = home_cat
    h1.save()
    if not h1.steps.exists():
        WorkoutStep.objects.create(workout=h1, order=1, description='Progressive bodyweight squat intervals designed to build quad endurance and hamstring tone.')

    h2, _ = Workout.objects.get_or_create(
        title='5 min morning mobility for lose body.',
        defaults={
            'duration_minutes': 6,
            'level': 'beginner',
            'flag': 'home',
            'category': home_cat,
            'is_active': True,
        }
    )
    h2.duration_minutes = 6
    h2.level = 'beginner'
    h2.flag = 'home'
    h2.category = home_cat
    h2.save()
    if not h2.steps.exists():
        WorkoutStep.objects.create(workout=h2, order=1, description='Unlock stiff joints and wake up your nervous system with full-range dynamic joint rotations.')


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('workout', '0005_assign_plan_categories'),
    ]

    operations = [
        migrations.RunPython(seed_figma_dashboard_data, reverse_func),
    ]
