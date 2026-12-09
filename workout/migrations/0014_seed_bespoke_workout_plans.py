# Generated for Bespoke Workout Plans from resources/bespoke_workout_plans.xlsx

from django.db import migrations


BESPOKE_PLAN_GUIDE = [{'plan': 'Resistance Training', 'schedule': 'Day 1', 'workout_day': 'Push', 'focus': 'Chest, shoulders, triceps'}, {'plan': 'Resistance Training', 'schedule': 'Day 2', 'workout_day': 'Pull', 'focus': 'Back, biceps, lower back'}, {'plan': 'Resistance Training', 'schedule': 'Day 3', 'workout_day': 'Legs', 'focus': 'Quadriceps, hamstrings, calves, core'}, {'plan': 'Home / Minimal Equipment', 'schedule': 'Day 1', 'workout_day': 'Push', 'focus': 'Bodyweight/light dumbbell push exercises'}, {'plan': 'Home / Minimal Equipment', 'schedule': 'Day 2', 'workout_day': 'Pull', 'focus': 'Bodyweight/light dumbbell pull exercises'}, {'plan': 'Home / Minimal Equipment', 'schedule': 'Day 3', 'workout_day': 'Legs', 'focus': 'Bodyweight/light dumbbell legs and core'}, {'plan': 'Both plans', 'schedule': 'Day 4', 'workout_day': 'Rest', 'focus': 'Recovery; repeat cycle or take additional rest days'}]

BESPOKE_EXERCISES = [{'id': 'Resistance|Push|01', 'muscle_group': 'Chest - Pectoralis', 'exercise': 'Alternating Dumbbell Bench Press', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Push|02', 'muscle_group': 'Chest - Pectoralis', 'exercise': 'Barbell Bench Press', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Push|03', 'muscle_group': 'Chest - Pectoralis', 'exercise': 'Chest Press', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'M', 'joint': 'M'}, {'id': 'Resistance|Push|04', 'muscle_group': 'Shoulders - Delts/Traps', 'exercise': 'Arnold Dumbbell Press', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Push|05', 'muscle_group': 'Shoulders - Delts/Traps', 'exercise': 'Dumbbell Alternating Shoulder Press', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Push|06', 'muscle_group': 'Shoulders - Delts/Traps', 'exercise': 'Dumbbell Front Raise', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Push|07', 'muscle_group': 'Shoulders - Rotator Cuff', 'exercise': 'Cable External Rotation', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'C', 'joint': 'S'}, {'id': 'Resistance|Push|08', 'muscle_group': 'Triceps', 'exercise': 'Forward Lean Dips', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Push|09', 'muscle_group': 'Triceps', 'exercise': 'Assisted Dips', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Push|10', 'muscle_group': 'Triceps', 'exercise': 'Bench Dips', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Pull|01', 'muscle_group': 'Back - Latissimus Dorsi', 'exercise': 'Assisted Pull-Up', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Pull|02', 'muscle_group': 'Back - Latissimus Dorsi', 'exercise': 'Close-Grip Lat Pulldown', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'M', 'joint': 'M'}, {'id': 'Resistance|Pull|03', 'muscle_group': 'Back - Latissimus Dorsi', 'exercise': 'Lat Pulldown', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'C', 'joint': 'M'}, {'id': 'Resistance|Pull|04', 'muscle_group': 'Back - Lat.Dorsi/Rhomboids', 'exercise': 'Bent-Over Alternating Dumbbell Row', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Pull|05', 'muscle_group': 'Back - Lat.Dorsi/Rhomboids', 'exercise': 'Bent-Over Barbell Row', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Pull|06', 'muscle_group': 'Back - Lat.Dorsi/Rhomboids', 'exercise': 'Bent-Over Dumbbell Row', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Pull|07', 'muscle_group': 'Biceps', 'exercise': 'Alternating Dumbbell Curl', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'S'}, {'id': 'Resistance|Pull|08', 'muscle_group': 'Biceps', 'exercise': 'Alternating Hammer Curl', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'S'}, {'id': 'Resistance|Pull|09', 'muscle_group': 'Biceps', 'exercise': 'Barbell Curl', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'S'}, {'id': 'Resistance|Pull|10', 'muscle_group': 'Lower Back - Erector Spinae', 'exercise': 'Alternating Superman', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|01', 'muscle_group': 'Abdominals - Lower', 'exercise': 'Reverse Crunch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|02', 'muscle_group': 'Abdominals - Obliques', 'exercise': 'Alternating Heel Touch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|03', 'muscle_group': 'Abdominals - Obliques', 'exercise': 'Cross Crunch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|04', 'muscle_group': 'Abdominals - Total', 'exercise': 'Front Plank (from knees)', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Static', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|05', 'muscle_group': 'Abdominals - Total', 'exercise': 'Front Plank (from toes)', 'level': 'Intermediate', 'ulc': 'Core', 'pp': 'Static', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|06', 'muscle_group': 'Abdominals - Total', 'exercise': 'Side-Plank (from knees)', 'level': 'Intermediate', 'ulc': 'Core', 'pp': 'Static', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|07', 'muscle_group': 'Abdominals - Upper', 'exercise': 'Bent Knee Sit-Up', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|08', 'muscle_group': 'Abdominals - Upper', 'exercise': 'Bent-Knee Crunch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|09', 'muscle_group': 'Abdominals - Upper', 'exercise': 'Crunch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Resistance|Legs|10', 'muscle_group': 'Calves - Gastrocnemius', 'exercise': 'Calf Press', 'level': 'Beginner', 'ulc': 'Lower', 'pp': 'Push', 'modality': 'M', 'joint': 'S'}, {'id': 'Home / Minimal Equipment|Push|01', 'muscle_group': 'Chest - Pectoralis', 'exercise': 'Alternating Dumbbell Bench Press', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Push|02', 'muscle_group': 'Chest - Pectoralis', 'exercise': 'Barbell Bench Press', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Push|03', 'muscle_group': 'Chest - Pectoralis', 'exercise': 'Dumbbell Bench Press', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Push|04', 'muscle_group': 'Shoulders - Delts/Traps', 'exercise': 'Arnold Dumbbell Press', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Push|05', 'muscle_group': 'Shoulders - Delts/Traps', 'exercise': 'Dumbbell Alternating Shoulder Press', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Push|06', 'muscle_group': 'Shoulders - Delts/Traps', 'exercise': 'Dumbbell Front Raise', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Push|07', 'muscle_group': 'Triceps', 'exercise': 'Forward Lean Dips', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Push|08', 'muscle_group': 'Triceps', 'exercise': 'Assisted Dips', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Push|09', 'muscle_group': 'Triceps', 'exercise': 'Bench Dips', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Pull|01', 'muscle_group': 'Back - Latissimus Dorsi', 'exercise': 'Assisted Pull-Up', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Pull|02', 'muscle_group': 'Back - Latissimus Dorsi', 'exercise': 'Pull-Up', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Pull|03', 'muscle_group': 'Back - Lat.Dorsi/Rhomboids', 'exercise': 'Bent-Over Alternating Dumbbell Row', 'level': 'Intermediate', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Pull|04', 'muscle_group': 'Back - Lat.Dorsi/Rhomboids', 'exercise': 'Bent-Over Barbell Row', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Pull|05', 'muscle_group': 'Back - Lat.Dorsi/Rhomboids', 'exercise': 'Bent-Over Dumbbell Row', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Pull|06', 'muscle_group': 'Biceps', 'exercise': 'Alternating Dumbbell Curl', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'S'}, {'id': 'Home / Minimal Equipment|Pull|07', 'muscle_group': 'Biceps', 'exercise': 'Alternating Hammer Curl', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'S'}, {'id': 'Home / Minimal Equipment|Pull|08', 'muscle_group': 'Biceps', 'exercise': 'Barbell Curl', 'level': 'Beginner', 'ulc': 'Upper', 'pp': 'Pull', 'modality': 'FW', 'joint': 'S'}, {'id': 'Home / Minimal Equipment|Pull|09', 'muscle_group': 'Lower Back - Erector Spinae', 'exercise': 'Alternating Superman', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Pull|10', 'muscle_group': 'Lower Back - Erector Spinae', 'exercise': 'Back Raise', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Pull', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|01', 'muscle_group': 'Abdominals - Lower', 'exercise': 'Reverse Crunch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|02', 'muscle_group': 'Abdominals - Obliques', 'exercise': 'Alternating Heel Touch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|03', 'muscle_group': 'Abdominals - Obliques', 'exercise': 'Cross Crunch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|04', 'muscle_group': 'Abdominals - Total', 'exercise': 'Front Plank (from knees)', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Static', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|05', 'muscle_group': 'Abdominals - Total', 'exercise': 'Front Plank (from toes)', 'level': 'Intermediate', 'ulc': 'Core', 'pp': 'Static', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|06', 'muscle_group': 'Abdominals - Total', 'exercise': 'Side-Plank (from knees)', 'level': 'Intermediate', 'ulc': 'Core', 'pp': 'Static', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|07', 'muscle_group': 'Abdominals - Upper', 'exercise': 'Bent Knee Sit-Up', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|08', 'muscle_group': 'Abdominals - Upper', 'exercise': 'Bent-Knee Crunch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|09', 'muscle_group': 'Abdominals - Upper', 'exercise': 'Crunch', 'level': 'Beginner', 'ulc': 'Core', 'pp': 'Push', 'modality': 'FW', 'joint': 'M'}, {'id': 'Home / Minimal Equipment|Legs|10', 'muscle_group': 'Calves - Gastrocnemius', 'exercise': 'Calf Raise - Seated', 'level': 'Beginner', 'ulc': 'Lower', 'pp': 'Push', 'modality': 'FW', 'joint': 'S'}]

MODALITY_MAP = {
    'FW': 'Free Weights',
    'C': 'Cables',
    'M': 'Machines',
}

JOINT_MAP = {
    'M': 'Multi-Joint (Compound)',
    'S': 'Single-Joint (Isolation)',
}

MUSCLE_GROUP_CATEGORY_MAP = {
    'Chest - Pectoralis': ('Chest', 'upper_body', ['Chest', 'Pectoralis', 'Upper Body']),
    'Shoulders - Delts/Traps': ('Shoulders', 'upper_body', ['Shoulders', 'Deltoids', 'Trapezius', 'Upper Body']),
    'Shoulders - Rotator Cuff': ('Shoulders', 'upper_body', ['Shoulders', 'Rotator Cuff', 'Upper Body']),
    'Triceps': ('Arms', 'upper_body', ['Arms', 'Triceps', 'Upper Body']),
    'Biceps': ('Arms', 'upper_body', ['Arms', 'Biceps', 'Upper Body']),
    'Back - Latissimus Dorsi': ('Back', 'upper_body', ['Back', 'Latissimus Dorsi', 'Upper Body']),
    'Back - Lat.Dorsi/Rhomboids': ('Back', 'upper_body', ['Back', 'Rhomboids', 'Latissimus Dorsi', 'Upper Body']),
    'Lower Back - Erector Spinae': ('Back', 'upper_body', ['Back', 'Lower Back', 'Erector Spinae', 'Core']),
    'Abdominals - Lower': ('Core', 'core', ['Core', 'Lower Abs', 'Abdominals']),
    'Abdominals - Upper': ('Core', 'core', ['Core', 'Upper Abs', 'Abdominals']),
    'Abdominals - Obliques': ('Core', 'core', ['Core', 'Obliques', 'Abdominals']),
    'Abdominals - Total': ('Core', 'core', ['Core', 'Total Abdominals']),
    'Calves - Gastrocnemius': ('Legs', 'lower_body', ['Legs', 'Calves', 'Gastrocnemius', 'Lower Body']),
}


def seed_bespoke_workout_plans(apps, schema_editor):
    Category = apps.get_model('workout', 'Category')
    Equipment = apps.get_model('workout', 'Equipment')
    Workout = apps.get_model('workout', 'Workout')
    WorkoutStep = apps.get_model('workout', 'WorkoutStep')
    WorkoutPlan = apps.get_model('workout', 'WorkoutPlan')
    WorkoutPlanExercise = apps.get_model('workout', 'WorkoutPlanExercise')

    # 1. Ensure core Categories exist
    cat_objs = {}
    core_cats = [
        ('Chest', 'chest', 'upper_body', 'body-chest'),
        ('Shoulders', 'shoulders', 'upper_body', 'body-shoulders'),
        ('Back', 'back', 'upper_body', 'body-back'),
        ('Arms', 'arms', 'upper_body', 'body-arms'),
        ('Legs', 'legs', 'lower_body', 'body-legs'),
        ('Core', 'core', 'core', 'body-core'),
        ('Strength & Weights', 'strength-weights', 'upper_body', 'dumbbell'),
        ('Home Workout', 'home-workout', 'upper_body', 'home'),
    ]
    for name, slug, region, icon in core_cats:
        c = Category.objects.filter(name__iexact=name).first()
        if not c:
            c = Category.objects.create(name=name, slug=slug, body_region=region, icon=icon)
        else:
            if not c.slug:
                c.slug = slug
            if not c.body_region:
                c.body_region = region
            if not c.icon:
                c.icon = icon
            c.save()
        cat_objs[name] = c

    # 2. Ensure Equipment records exist
    eq_objs = {}
    eq_list = ['Dumbbell', 'Barbell', 'Cable', 'Machine', 'Bodyweight']
    for eq_name in eq_list:
        eq = Equipment.objects.filter(title__iexact=eq_name).first()
        if not eq:
            eq = Equipment.objects.create(
                title=eq_name,
                description=f'{eq_name} training equipment for resistance exercises.'
            )
        eq_objs[eq_name] = eq

    # 3. Create or update Workout entries for all unique exercises
    unique_ex_map = {}
    for ex in BESPOKE_EXERCISES:
        name = ex['exercise'].strip()
        if name not in unique_ex_map:
            unique_ex_map[name] = ex

    for name, ex in unique_ex_map.items():
        mg = ex['muscle_group']
        mod = ex['modality']
        jt = ex['joint']
        pp = ex['pp']
        lvl = (ex['level'] or 'beginner').lower()
        if lvl not in ['beginner', 'intermediate', 'hard']:
            lvl = 'intermediate' if 'inter' in lvl else ('hard' if 'adv' in lvl else 'beginner')

        cat_info = MUSCLE_GROUP_CATEGORY_MAP.get(mg, ('Strength & Weights', 'upper_body', [mg]))
        category_obj = cat_objs.get(cat_info[0], cat_objs['Strength & Weights'])
        target_muscles = cat_info[2]

        is_plank = 'plank' in name.lower()
        sets_val = '3' if is_plank else '3-4'
        reps_val = '30s-60s' if is_plank else ('8-12' if lvl == 'intermediate' else '10-15')
        rest_val = '45s' if is_plank else '60s'

        is_home = 'home' in ex['id'].lower() or mod == 'FW'
        flag_val = 'home' if is_home else 'gym'

        workout = Workout.objects.filter(title__iexact=name).first()
        if not workout:
            workout = Workout.objects.create(
                title=name,
                level=lvl,
                flag=flag_val,
                sets=sets_val,
                reps=reps_val,
                rest=rest_val,
                target_muscles=target_muscles,
                category=category_obj,
                duration_minutes=15,
                calories=120,
                is_active=True,
            )
        else:
            workout.level = lvl
            workout.flag = flag_val
            workout.sets = sets_val
            workout.reps = reps_val
            workout.rest = rest_val
            workout.target_muscles = target_muscles
            if not workout.category:
                workout.category = category_obj
            workout.save()

        # Attach equipment
        if mod == 'FW':
            if 'barbell' in name.lower():
                workout.equipment.add(eq_objs['Barbell'])
            elif 'dumbbell' in name.lower() or 'arnold' in name.lower():
                workout.equipment.add(eq_objs['Dumbbell'])
            else:
                workout.equipment.add(eq_objs['Bodyweight'])
        elif mod == 'C':
            workout.equipment.add(eq_objs['Cable'])
        elif mod == 'M':
            workout.equipment.add(eq_objs['Machine'])

        # Create steps if missing
        if not workout.steps.exists():
            mod_label = MODALITY_MAP.get(mod, mod)
            jt_label = JOINT_MAP.get(jt, jt)
            WorkoutStep.objects.create(
                workout=workout,
                order=1,
                description=f'Set up with proper posture for {name}. Engage your core and focus on your {mg}.'
            )
            WorkoutStep.objects.create(
                workout=workout,
                order=2,
                description=f'Perform the {pp.lower()} movement using {mod_label.lower()} mechanics ({jt_label}), maintaining controlled form.'
            )
            WorkoutStep.objects.create(
                workout=workout,
                order=3,
                description=f'Return smoothly to the initial position while inhaling. Repeat for {reps_val} repetitions across {sets_val} sets.'
            )

    # 4. Group exercises by plan and day
    from collections import defaultdict
    plan_days = defaultdict(lambda: defaultdict(list))
    for ex in BESPOKE_EXERCISES:
        parts = ex['id'].split('|')
        plan_key = parts[0]
        day_key = parts[1]
        plan_days[plan_key][day_key].append(ex)

    # 5. Create Daily Split Plans
    daily_configs = [
        {
            'plan_key': 'Resistance',
            'day_key': 'Push',
            'title': 'Resistance Training - Day 1: Push',
            'description': 'Bespoke Resistance Training Day 1 (Push Routine). Targeted exercises for chest, shoulders, and triceps.',
            'category': cat_objs['Strength & Weights'],
            'location': 'gym',
            'level': 'intermediate',
            'goal': 'muscle_gain',
            'eq_note': 'Free Weights & Machines',
        },
        {
            'plan_key': 'Resistance',
            'day_key': 'Pull',
            'title': 'Resistance Training - Day 2: Pull',
            'description': 'Bespoke Resistance Training Day 2 (Pull Routine). Targeted exercises for back, biceps, and lower back.',
            'category': cat_objs['Strength & Weights'],
            'location': 'gym',
            'level': 'intermediate',
            'goal': 'strength',
            'eq_note': 'Free Weights & Machines',
        },
        {
            'plan_key': 'Resistance',
            'day_key': 'Legs',
            'title': 'Resistance Training - Day 3: Legs',
            'description': 'Bespoke Resistance Training Day 3 (Legs & Core Routine). Targeted exercises for quadriceps, hamstrings, calves, and core.',
            'category': cat_objs['Strength & Weights'],
            'location': 'gym',
            'level': 'beginner',
            'goal': 'strength',
            'eq_note': 'Free Weights & Machines',
        },
        {
            'plan_key': 'Home / Minimal Equipment',
            'day_key': 'Push',
            'title': 'Home / Minimal Equipment - Day 1: Push',
            'description': 'Bespoke Home & Minimal Equipment Day 1 (Push Routine). Effective bodyweight and dumbbell push exercises.',
            'category': cat_objs['Home Workout'],
            'location': 'home',
            'level': 'beginner',
            'goal': 'general_fitness',
            'eq_note': 'Dumbbells & Bodyweight',
        },
        {
            'plan_key': 'Home / Minimal Equipment',
            'day_key': 'Pull',
            'title': 'Home / Minimal Equipment - Day 2: Pull',
            'description': 'Bespoke Home & Minimal Equipment Day 2 (Pull Routine). Effective bodyweight and dumbbell pull exercises.',
            'category': cat_objs['Home Workout'],
            'location': 'home',
            'level': 'beginner',
            'goal': 'general_fitness',
            'eq_note': 'Dumbbells & Bodyweight',
        },
        {
            'plan_key': 'Home / Minimal Equipment',
            'day_key': 'Legs',
            'title': 'Home / Minimal Equipment - Day 3: Legs',
            'description': 'Bespoke Home & Minimal Equipment Day 3 (Legs & Core Routine). Effective bodyweight and dumbbell legs and core exercises.',
            'category': cat_objs['Home Workout'],
            'location': 'home',
            'level': 'beginner',
            'goal': 'general_fitness',
            'eq_note': 'Dumbbells & Bodyweight',
        },
    ]

    for cfg in daily_configs:
        ex_list = plan_days[cfg['plan_key']][cfg['day_key']]
        total_time = len(ex_list) * 45 * 3
        duration_min = max(20, total_time // 60)
        calories = duration_min * 7

        plan = WorkoutPlan.objects.filter(title__iexact=cfg['title']).first()
        defaults_dict = {
            'description': cfg['description'],
            'goal': cfg['goal'],
            'level': cfg['level'],
            'location': cfg['location'],
            'min_session_duration': max(15, duration_min - 10),
            'max_session_duration': duration_min + 10,
            'min_days_per_week': 3,
            'max_days_per_week': 4,
            'total_time_seconds': total_time,
            'estimated_calories': calories,
            'equipment_note': cfg['eq_note'],
            'category': cfg['category'],
            'is_active': True,
        }
        if not plan:
            plan = WorkoutPlan.objects.create(title=cfg['title'], **defaults_dict)
        else:
            for k, v in defaults_dict.items():
                setattr(plan, k, v)
            plan.save()

        plan.exercises.all().delete()
        plan_exercises = []
        for idx, ex in enumerate(ex_list, start=1):
            mod_label = MODALITY_MAP.get(ex['modality'], ex['modality'])
            jt_label = JOINT_MAP.get(ex['joint'], ex['joint'])
            sub = f"{ex['muscle_group']} • {mod_label}"
            desc = f"{ex['pp']} movement targeting {ex['muscle_group']}. Modality: {mod_label}. Mechanics: {jt_label}."
            plan_exercises.append(
                WorkoutPlanExercise(
                    plan=plan,
                    order=idx,
                    title=ex['exercise'],
                    subtitle=sub,
                    target_muscles=[ex['muscle_group'], f"{ex['ulc']} Body"],
                    description=desc,
                    time_seconds=45,
                )
            )
        WorkoutPlanExercise.objects.bulk_create(plan_exercises)

    # 6. Create Full Multi-Day Program Plans
    full_programs = [
        {
            'plan_key': 'Resistance',
            'title': 'Resistance Training - Full Body Split Program',
            'description': 'Comprehensive 4-Day Cycle Resistance Training Program covering Day 1 Push, Day 2 Pull, Day 3 Legs & Core, with Day 4 Rest & Recovery.',
            'category': cat_objs['Strength & Weights'],
            'location': 'gym',
            'level': 'intermediate',
            'goal': 'muscle_gain',
            'eq_note': 'Free Weights & Machines',
            'days': ['Push', 'Pull', 'Legs'],
        },
        {
            'plan_key': 'Home / Minimal Equipment',
            'title': 'Home / Minimal Equipment - Full Body Split Program',
            'description': 'Comprehensive 4-Day Cycle Home & Minimal Equipment Program covering Day 1 Push, Day 2 Pull, Day 3 Legs & Core, with Day 4 Rest & Recovery.',
            'category': cat_objs['Home Workout'],
            'location': 'home',
            'level': 'beginner',
            'goal': 'general_fitness',
            'eq_note': 'Dumbbells & Bodyweight',
            'days': ['Push', 'Pull', 'Legs'],
        },
    ]

    for prog in full_programs:
        all_ex = []
        for d in prog['days']:
            all_ex.extend(plan_days[prog['plan_key']][d])

        total_time = len(all_ex) * 45 * 3
        duration_min = max(30, (len(all_ex) // len(prog['days'])) * 45 * 3 // 60)
        calories = duration_min * 7

        plan = WorkoutPlan.objects.filter(title__iexact=prog['title']).first()
        defaults_dict = {
            'description': prog['description'],
            'goal': prog['goal'],
            'level': prog['level'],
            'location': prog['location'],
            'min_session_duration': max(20, duration_min - 10),
            'max_session_duration': duration_min + 15,
            'min_days_per_week': 3,
            'max_days_per_week': 4,
            'total_time_seconds': total_time,
            'estimated_calories': calories,
            'equipment_note': prog['eq_note'],
            'category': prog['category'],
            'is_active': True,
        }
        if not plan:
            plan = WorkoutPlan.objects.create(title=prog['title'], **defaults_dict)
        else:
            for k, v in defaults_dict.items():
                setattr(plan, k, v)
            plan.save()

        plan.exercises.all().delete()
        plan_exercises = []
        for idx, ex in enumerate(all_ex, start=1):
            mod_label = MODALITY_MAP.get(ex['modality'], ex['modality'])
            jt_label = JOINT_MAP.get(ex['joint'], ex['joint'])
            sub = f"{ex['muscle_group']} • {mod_label}"
            desc = f"{ex['pp']} movement targeting {ex['muscle_group']}. Modality: {mod_label}. Mechanics: {jt_label}."
            plan_exercises.append(
                WorkoutPlanExercise(
                    plan=plan,
                    order=idx,
                    title=ex['exercise'],
                    subtitle=sub,
                    target_muscles=[ex['muscle_group'], f"{ex['ulc']} Body"],
                    description=desc,
                    time_seconds=45,
                )
            )
        WorkoutPlanExercise.objects.bulk_create(plan_exercises)


def reverse_bespoke_plans(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('workout', '0013_seed_equipment_and_workout_assets'),
    ]

    operations = [
        migrations.RunPython(seed_bespoke_workout_plans, reverse_bespoke_plans),
    ]
