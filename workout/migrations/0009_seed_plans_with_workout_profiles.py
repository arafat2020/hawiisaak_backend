from django.db import migrations


def seed_workout_plans_with_profile_choices(apps, schema_editor):
    Category = apps.get_model('workout', 'Category')
    WorkoutPlan = apps.get_model('workout', 'WorkoutPlan')
    WorkoutPlanExercise = apps.get_model('workout', 'WorkoutPlanExercise')

    warm_up_cat = Category.objects.filter(name='Warm Up').first()
    home_cat = Category.objects.filter(name='Home Workout').first()
    weights_cat, _ = Category.objects.get_or_create(name='Strength & Weights')
    cardio_cat, _ = Category.objects.get_or_create(name='Cardio Training')
    barbell_cat, _ = Category.objects.get_or_create(name='Barbell Compound')

    # Update existing Figma plans with appropriate fitness profile metadata
    burn = WorkoutPlan.objects.filter(title__icontains='Bodyweight Burn').first()
    if burn:
        burn.goal = 'fat_loss'
        burn.location = 'home'
        burn.level = 'beginner'
        burn.min_session_duration = 20
        burn.max_session_duration = 35
        burn.min_days_per_week = 3
        burn.max_days_per_week = 5
        burn.save()

    squats = WorkoutPlan.objects.filter(title__icontains='5 sets squats').first()
    if squats:
        squats.goal = 'strength'
        squats.location = 'home'
        squats.level = 'beginner'
        squats.min_session_duration = 15
        squats.max_session_duration = 30
        squats.min_days_per_week = 3
        squats.max_days_per_week = 4
        squats.save()

    mobility = WorkoutPlan.objects.filter(title__icontains='morning mobility').first()
    if mobility:
        mobility.goal = 'general_fitness'
        mobility.location = 'home'
        mobility.level = 'beginner'
        mobility.min_session_duration = 10
        mobility.max_session_duration = 20
        mobility.min_days_per_week = 3
        mobility.max_days_per_week = 7
        mobility.save()

    yoga = WorkoutPlan.objects.filter(title__icontains='Yoga').first()
    if yoga:
        yoga.goal = 'general_fitness'
        yoga.location = 'home'
        yoga.level = 'beginner'
        yoga.min_session_duration = 20
        yoga.max_session_duration = 40
        yoga.min_days_per_week = 2
        yoga.max_days_per_week = 5
        yoga.save()

    # Create diverse new plans across goals and locations
    plans_data = [
        {
            'title': 'Upper Body Hypertrophy Blast',
            'description': 'A dumbbell and barbell upper body gym session targeting chest, shoulders, back, and arms for maximum muscle gain.',
            'goal': 'muscle_gain',
            'location': 'gym',
            'level': 'intermediate',
            'min_session_duration': 40,
            'max_session_duration': 60,
            'min_days_per_week': 4,
            'max_days_per_week': 5,
            'total_time_seconds': 2700,
            'estimated_calories': 260,
            'equipment_note': 'Dumbbells, Barbell, Bench',
            'category': weights_cat,
            'exercises': [
                {'order': 1, 'title': 'Dumbbell Bench Press', 'subtitle': 'Chest • Power', 'time_seconds': 60, 'description': 'Press dumbbells upward from chest level.'},
                {'order': 2, 'title': 'Barbell Bent Over Row', 'subtitle': 'Back • Lats', 'time_seconds': 60, 'description': 'Hinge at hips and pull bar to lower chest.'},
                {'order': 3, 'title': 'Overhead Dumbbell Press', 'subtitle': 'Shoulders', 'time_seconds': 45, 'description': 'Press dumbbells overhead keeping core tight.'},
                {'order': 4, 'title': 'Biceps Cable Curl', 'subtitle': 'Biceps • Arms', 'time_seconds': 45, 'description': 'Curl handle with full contraction at the top.'},
            ]
        },
        {
            'title': 'Pure Heavy Strength Protocol',
            'description': 'Heavy compound powerlifting specialization for deadlift, bench, and back squat strength in the gym.',
            'goal': 'strength',
            'location': 'gym',
            'level': 'advanced',
            'min_session_duration': 60,
            'max_session_duration': 90,
            'min_days_per_week': 3,
            'max_days_per_week': 4,
            'total_time_seconds': 3600,
            'estimated_calories': 380,
            'equipment_note': 'Barbell, Power Rack, Plates',
            'category': barbell_cat,
            'exercises': [
                {'order': 1, 'title': 'Barbell Back Squat', 'subtitle': 'Quads • Glutes', 'time_seconds': 90, 'description': 'Heavy 5x5 compound squat.'},
                {'order': 2, 'title': 'Barbell Flat Bench Press', 'subtitle': 'Chest • Triceps', 'time_seconds': 90, 'description': 'Heavy 5x5 bench press with arch.'},
                {'order': 3, 'title': 'Barbell Deadlift', 'subtitle': 'Hamstrings • Posterior', 'time_seconds': 120, 'description': 'Drive through floor to full hip lockout.'},
            ]
        },
        {
            'title': 'HIIT Cardio Stamina & Endurance',
            'description': 'High-intensity interval stamina training to build cardiovascular lung capacity, VO2 max, and stamina at home.',
            'goal': 'endurance',
            'location': 'home',
            'level': 'intermediate',
            'min_session_duration': 30,
            'max_session_duration': 45,
            'min_days_per_week': 3,
            'max_days_per_week': 5,
            'total_time_seconds': 1800,
            'estimated_calories': 240,
            'equipment_note': 'No equipment',
            'category': cardio_cat,
            'exercises': [
                {'order': 1, 'title': 'High Knees Sprint', 'subtitle': 'Cardio • Pacing', 'time_seconds': 45, 'description': 'Drive knees up quickly with pump.'},
                {'order': 2, 'title': 'Burpees', 'subtitle': 'Full Body • Stamina', 'time_seconds': 45, 'description': 'Drop down, jump feet out, push up and explode.'},
                {'order': 3, 'title': 'Mountain Climbers', 'subtitle': 'Core • Cardio', 'time_seconds': 45, 'description': 'Rapid knee drives in pushup plank.'},
                {'order': 4, 'title': 'Jumping Jacks Tempo', 'subtitle': 'Endurance', 'time_seconds': 60, 'description': 'Continuous rhythmic jumping.'},
            ]
        },
        {
            'title': 'Gym Full Body Fat Shredder',
            'description': 'Fast-paced machine and free weight circuit designed to burn maximum calories and accelerate fat loss in the gym.',
            'goal': 'fat_loss',
            'location': 'gym',
            'level': 'intermediate',
            'min_session_duration': 45,
            'max_session_duration': 60,
            'min_days_per_week': 4,
            'max_days_per_week': 5,
            'total_time_seconds': 2400,
            'estimated_calories': 350,
            'equipment_note': 'Kettlebells, Dumbbells, Cable',
            'category': weights_cat,
            'exercises': [
                {'order': 1, 'title': 'Kettlebell Swings', 'subtitle': 'Glutes • Cardio', 'time_seconds': 45, 'description': 'Explosive hip hinge driving kettlebell forward.'},
                {'order': 2, 'title': 'Dumbbell Thrusters', 'subtitle': 'Quads • Shoulders', 'time_seconds': 45, 'description': 'Squat deep and press dumbbells overhead in one fluid movement.'},
                {'order': 3, 'title': 'Cable Woodchopper', 'subtitle': 'Obliques • Core', 'time_seconds': 45, 'description': 'Rotate torso diagonally across body.'},
            ]
        },
        {
            'title': 'Home Daily General Fitness & Core',
            'description': 'Balanced everyday fitness routine to stay active, build lean functional tone, and protect joint health with zero equipment.',
            'goal': 'general_fitness',
            'location': 'home',
            'level': 'beginner',
            'min_session_duration': 20,
            'max_session_duration': 35,
            'min_days_per_week': 3,
            'max_days_per_week': 6,
            'total_time_seconds': 1200,
            'estimated_calories': 130,
            'equipment_note': 'No equipment',
            'category': home_cat,
            'exercises': [
                {'order': 1, 'title': 'Bodyweight Squats', 'subtitle': 'Legs • Core', 'time_seconds': 45, 'description': 'Smooth controlled reps with tall chest.'},
                {'order': 2, 'title': 'Incline Push-Ups', 'subtitle': 'Chest • Shoulders', 'time_seconds': 45, 'description': 'Hands on bench or floor, steady tempo.'},
                {'order': 3, 'title': 'Dead Bug', 'subtitle': 'Deep Core', 'time_seconds': 45, 'description': 'Opposite arm and leg extension keeping lower back pinned.'},
                {'order': 4, 'title': 'Glute Bridge Hold', 'subtitle': 'Posterior Chain', 'time_seconds': 45, 'description': 'Squeeze glutes at top of bridge hold.'},
            ]
        },
        {
            'title': 'Home Dumbbell Muscle Builder',
            'description': 'Full-body muscle hyperthrophy sculpting with a pair of adjustable home dumbbells.',
            'goal': 'muscle_gain',
            'location': 'home',
            'level': 'beginner',
            'min_session_duration': 25,
            'max_session_duration': 40,
            'min_days_per_week': 3,
            'max_days_per_week': 4,
            'total_time_seconds': 1800,
            'estimated_calories': 200,
            'equipment_note': 'Dumbbells',
            'category': home_cat,
            'exercises': [
                {'order': 1, 'title': 'Goblet Squat', 'subtitle': 'Quads • Glutes', 'time_seconds': 45, 'description': 'Hold dumbbell at chest and squat deep.'},
                {'order': 2, 'title': 'Dumbbell Floor Press', 'subtitle': 'Chest • Triceps', 'time_seconds': 45, 'description': 'Press dumbbells from floor with elbows at 45 degrees.'},
                {'order': 3, 'title': 'Single Arm Dumbbell Row', 'subtitle': 'Back • Lats', 'time_seconds': 45, 'description': 'Pull dumbbell up to hip with flat back.'},
            ]
        },
        {
            'title': 'Treadmill Interval & Gym Cardio',
            'description': 'Aerobic and anaerobic threshold intervals on treadmill and rowing machine in the gym.',
            'goal': 'endurance',
            'location': 'gym',
            'level': 'intermediate',
            'min_session_duration': 30,
            'max_session_duration': 50,
            'min_days_per_week': 3,
            'max_days_per_week': 5,
            'total_time_seconds': 2100,
            'estimated_calories': 320,
            'equipment_note': 'Treadmill, Rower',
            'category': cardio_cat,
            'exercises': [
                {'order': 1, 'title': 'Treadmill Incline Run', 'subtitle': 'Cardio • Legs', 'time_seconds': 60, 'description': 'Sprint at 4% incline.'},
                {'order': 2, 'title': 'Rowing Machine Sprint', 'subtitle': 'Full Body • Aerobic', 'time_seconds': 60, 'description': 'High stroke rate 500m split.'},
                {'order': 3, 'title': 'Box Jump Burpee', 'subtitle': 'Explosive Cardio', 'time_seconds': 45, 'description': 'Jump onto box and drop into burpee.'},
            ]
        },
        {
            'title': 'Gym Functional Conditioning',
            'description': 'Full body dynamic movement, cable rotations, and functional stamina in the gym.',
            'goal': 'general_fitness',
            'location': 'gym',
            'level': 'intermediate',
            'min_session_duration': 35,
            'max_session_duration': 55,
            'min_days_per_week': 3,
            'max_days_per_week': 5,
            'total_time_seconds': 2400,
            'estimated_calories': 270,
            'equipment_note': 'Kettlebells, Cable machine, Medicine ball',
            'category': weights_cat,
            'exercises': [
                {'order': 1, 'title': 'Medicine Ball Slam', 'subtitle': 'Power • Core', 'time_seconds': 45, 'description': 'Slam ball to ground with full abdominal crunch.'},
                {'order': 2, 'title': 'Farmer Walk', 'subtitle': 'Grip • Core', 'time_seconds': 60, 'description': 'Carry heavy kettlebells with upright posture.'},
                {'order': 3, 'title': 'Cable Face Pull', 'subtitle': 'Rear Delts • Posture', 'time_seconds': 45, 'description': 'Pull rope attachment to eye level.'},
            ]
        },
    ]

    for data in plans_data:
        exercises = data.pop('exercises', [])
        plan, created = WorkoutPlan.objects.get_or_create(
            title=data['title'],
            defaults=dict(data, is_active=True)
        )
        if not created:
            for k, v in data.items():
                setattr(plan, k, v)
            plan.save()

        if created or not plan.exercises.exists():
            plan.exercises.all().delete()
            for ex in exercises:
                WorkoutPlanExercise.objects.create(plan=plan, **ex)


class Migration(migrations.Migration):

    dependencies = [
        ('workout', '0008_workoutplan_goal_workoutplan_location_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_workout_plans_with_profile_choices, reverse_code=migrations.RunPython.noop),
    ]
