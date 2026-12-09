from django.db import migrations

MODALITY_MAP = {
    'FW': 'Free Weights',
    'C': 'Cables',
    'M': 'Machines',
}

JOINT_MAP = {
    'M': 'Multi-Joint (Compound)',
    'S': 'Single-Joint (Isolation)',
}

SCHEDULE_GUIDE = [
    {
        'day_number': 1,
        'day_name': 'Day 1',
        'split_name': 'Push',
        'title': 'Day 1: Push',
        'focus_resistance': 'Chest, shoulders, triceps',
        'focus_home': 'Bodyweight/light dumbbell push exercises',
        'is_rest_day': False,
        'rest_note': '',
    },
    {
        'day_number': 2,
        'day_name': 'Day 2',
        'split_name': 'Pull',
        'title': 'Day 2: Pull',
        'focus_resistance': 'Back, biceps, lower back',
        'focus_home': 'Bodyweight/light dumbbell pull exercises',
        'is_rest_day': False,
        'rest_note': '',
    },
    {
        'day_number': 3,
        'day_name': 'Day 3',
        'split_name': 'Legs',
        'title': 'Day 3: Legs',
        'focus_resistance': 'Quadriceps, hamstrings, calves, core',
        'focus_home': 'Bodyweight/light dumbbell legs and core',
        'is_rest_day': False,
        'rest_note': '',
    },
    {
        'day_number': 4,
        'day_name': 'Day 4',
        'split_name': 'Rest',
        'title': 'Day 4: Rest / Recovery',
        'focus_resistance': 'Recovery; repeat cycle or take additional rest days',
        'focus_home': 'Recovery; repeat cycle or take additional rest days',
        'is_rest_day': True,
        'rest_note': 'Recovery; repeat cycle or take additional rest days',
    },
]


def seed_plan_days_and_metadata(apps, schema_editor):
    WorkoutPlan = apps.get_model('workout', 'WorkoutPlan')
    WorkoutPlanDay = apps.get_model('workout', 'WorkoutPlanDay')
    WorkoutPlanExercise = apps.get_model('workout', 'WorkoutPlanExercise')
    Workout = apps.get_model('workout', 'Workout')

    # Import BESPOKE_EXERCISES from migration 0014
    import importlib
    mig14 = importlib.import_module('workout.migrations.0014_seed_bespoke_workout_plans')
    bespoke_exercises = mig14.BESPOKE_EXERCISES

    # Index exercises by (plan_key, day_key, title)
    exercise_dict = {}
    for ex in bespoke_exercises:
        parts = ex['id'].split('|')
        plan_k = 'Resistance' if 'Resistance' in parts[0] else 'Home'
        day_k = parts[1].strip()
        name_k = ex['exercise'].strip().lower()
        exercise_dict[(plan_k, day_k, name_k)] = ex
        exercise_dict[(plan_k, name_k)] = ex
        exercise_dict[name_k] = ex

    # Find the multi-day program plans
    programs = [
        {
            'plan_key': 'Resistance',
            'titles': ['Resistance Training - Full Body Split Program', 'Resistance Training', 'Gym / Resistance Training'],
            'is_home': False,
        },
        {
            'plan_key': 'Home',
            'titles': ['Home / Minimal Equipment - Full Body Split Program', 'Home / Minimal Equipment'],
            'is_home': True,
        },
    ]

    for prog in programs:
        for p_title in prog['titles']:
            plan = WorkoutPlan.objects.filter(title__iexact=p_title).first()
            if not plan:
                continue

            # Ensure 4 days exist for this plan
            day_objects = {}
            for sched in SCHEDULE_GUIDE:
                focus = sched['focus_home'] if prog['is_home'] else sched['focus_resistance']
                pday = WorkoutPlanDay.objects.filter(plan=plan, day_number=sched['day_number']).first()
                if not pday:
                    pday = WorkoutPlanDay.objects.create(
                        plan=plan,
                        day_number=sched['day_number'],
                        day_name=sched['day_name'],
                        split_name=sched['split_name'],
                        title=sched['title'],
                        focus=focus,
                        is_rest_day=sched['is_rest_day'],
                        rest_note=sched['rest_note'],
                        order=sched['day_number'],
                    )
                else:
                    pday.day_name = sched['day_name']
                    pday.split_name = sched['split_name']
                    pday.title = sched['title']
                    pday.focus = focus
                    pday.is_rest_day = sched['is_rest_day']
                    pday.rest_note = sched['rest_note']
                    pday.order = sched['day_number']
                    pday.save()
                day_objects[sched['split_name']] = pday

            # Now link plan's exercises to the correct plan_day and populate metadata
            for pex in plan.exercises.all():
                name_clean = pex.title.strip().lower()
                meta = exercise_dict.get((prog['plan_key'], name_clean)) or exercise_dict.get(name_clean)

                target_day_name = 'Push'
                if meta:
                    parts = meta['id'].split('|')
                    target_day_name = parts[1]
                    mod_label = MODALITY_MAP.get(meta.get('modality'), meta.get('modality', ''))
                    jt_label = JOINT_MAP.get(meta.get('joint'), meta.get('joint', ''))

                    pex.day_name = target_day_name
                    pex.day_number = 1 if target_day_name == 'Push' else (2 if target_day_name == 'Pull' else 3)
                    pex.muscle_group = meta.get('muscle_group', '')
                    pex.difficulty_level = meta.get('level', '')
                    pex.ulc = meta.get('ulc', '')
                    pex.movement_pattern = meta.get('pp', '')
                    pex.modality = mod_label
                    pex.joint = jt_label
                else:
                    # Infer day from title/subtitle
                    sub = (pex.subtitle or '').lower()
                    if 'back' in sub or 'bicep' in sub:
                        pex.day_name = 'Pull'
                        pex.day_number = 2
                    elif 'leg' in sub or 'calf' in sub or 'core' in sub or 'abs' in sub:
                        pex.day_name = 'Legs'
                        pex.day_number = 3
                    else:
                        pex.day_name = 'Push'
                        pex.day_number = 1

                if pex.day_name in day_objects:
                    pex.plan_day = day_objects[pex.day_name]

                # Match Workout catalog item
                w_match = Workout.objects.filter(is_active=True, title__iexact=pex.title.strip()).first()
                if not w_match:
                    w_match = Workout.objects.filter(is_active=True, title__icontains=pex.title.strip()).first()
                if w_match:
                    pex.workout = w_match

                pex.save()


def reverse_plan_days(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('workout', '0015_workoutplanexercise_day_name_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_plan_days_and_metadata, reverse_plan_days),
    ]

