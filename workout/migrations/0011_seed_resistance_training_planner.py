import os
import xlrd
from django.db import migrations


def seed_resistance_training_planner(apps, schema_editor):
    Category = apps.get_model('workout', 'Category')
    WorkoutPlan = apps.get_model('workout', 'WorkoutPlan')
    WorkoutPlanExercise = apps.get_model('workout', 'WorkoutPlanExercise')

    # Categories
    strength_cat, _ = Category.objects.get_or_create(name='Strength & Weights')
    home_cat, _ = Category.objects.get_or_create(name='Home Workout')
    bodyweight_cat, _ = Category.objects.get_or_create(name='Body Weight')
    cable_cat, _ = Category.objects.get_or_create(name='Cable')
    machine_cat, _ = Category.objects.get_or_create(name='Machine')
    dumbbell_cat, _ = Category.objects.get_or_create(name='Dumbbell')

    # Resolve Excel file path
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    excel_path = os.path.join(base_dir, 'resources', 'resist_train_planner.xls')

    if not os.path.exists(excel_path):
        # Fallback to direct path in case of container mount
        excel_path = '/app/resources/resist_train_planner.xls'

    if not os.path.exists(excel_path):
        print(f"Warning: Excel file not found at {excel_path}")
        return

    wb = xlrd.open_workbook(excel_path)
    sheet = wb.sheet_by_name('Exercise List')

    # Read all rows starting from row 19 (row index 19 is row 20 in 1-based indexing)
    from collections import defaultdict
    by_mg_lvl = defaultdict(list)

    for r in range(19, sheet.nrows):
        mg = str(sheet.cell_value(r, 1)).strip()
        name = str(sheet.cell_value(r, 2)).strip()
        lvl = str(sheet.cell_value(r, 3)).strip().lower()
        ulc = str(sheet.cell_value(r, 4)).strip()
        pp = str(sheet.cell_value(r, 5)).strip()
        mod = str(sheet.cell_value(r, 6)).strip()
        jt = str(sheet.cell_value(r, 7)).strip()
        if name and mg:
            by_mg_lvl[(mg, lvl)].append({
                'name': name,
                'ulc': ulc,
                'pp': pp,
                'mod': mod,
                'jt': jt,
            })

    # Clear previous synthetic plans that do not correspond to the Resistance Training Planner
    # (Keeps user logs intact by updating or creating)
    WorkoutPlan.objects.exclude(
        title__in=[
            'Bodyweight Burn',
            'Core Crusher',
            'Upper Body Blast',
            'Leg Day Power',
            'Morning Energizer',
            '5 Min Bodyweight Burn: Your Second Strenght Class',
            '20-Min Yoga Restoreative Class',
            '5 sets squats for increase leg strength.',
            '5 min morning mobility for lose body.',
        ]
    ).filter(is_active=True).update(is_active=False)

    # Modality and Joint mapping helpers
    modality_map = {
        'FW': 'Free Weights',
        'C': 'Cables',
        'M': 'Machine',
    }
    joint_map = {
        'M': 'Multi-Joint (Compound)',
        'S': 'Single-Joint (Isolation)',
    }

    # Iterate over the 41 muscle group + level combinations
    for (mg, lvl), exercises in by_mg_lvl.items():
        title = f"{mg} - {lvl.capitalize()} Routine"

        mods_present = set(ex['mod'] for ex in exercises)
        if mods_present == {'FW'}:
            eq_note = 'Free Weights'
            cat = dumbbell_cat
            loc = 'home' if lvl == 'beginner' else 'gym'
        elif mods_present == {'C'}:
            eq_note = 'Cables'
            cat = cable_cat
            loc = 'gym'
        elif mods_present == {'M'}:
            eq_note = 'Machines'
            cat = machine_cat
            loc = 'gym'
        else:
            eq_note = 'Free Weights & Machines'
            cat = strength_cat
            loc = 'gym'

        # Goal mapping based on region and level
        ulc_present = set(ex['ulc'] for ex in exercises)
        if 'Core' in ulc_present:
            goal = 'general_fitness' if lvl == 'beginner' else 'strength'
        elif lvl == 'advanced':
            goal = 'muscle_gain'
        else:
            goal = 'strength'

        time_per_ex = 45
        total_time = len(exercises) * time_per_ex * 3  # ~3 sets per exercise
        duration_min = max(15, total_time // 60)
        calories = duration_min * 7

        desc = (
            f"Curated {lvl.capitalize()} resistance training routine targeting {mg}. "
            f"Features {len(exercises)} targeted exercises covering {eq_note.lower()} modalities."
        )

        plan, _ = WorkoutPlan.objects.update_or_create(
            title=title,
            defaults={
                'description': desc,
                'goal': goal,
                'level': lvl if lvl in ['beginner', 'intermediate', 'advanced'] else 'beginner',
                'location': loc,
                'min_session_duration': max(15, duration_min - 10),
                'max_session_duration': duration_min + 10,
                'min_days_per_week': 3,
                'max_days_per_week': 4,
                'total_time_seconds': total_time,
                'estimated_calories': calories,
                'equipment_note': eq_note,
                'category': cat,
                'is_active': True,
            }
        )

        # Re-create exercises for this plan
        plan.exercises.all().delete()
        plan_exercises = []
        for idx, ex in enumerate(exercises, start=1):
            mod_label = modality_map.get(ex['mod'], ex['mod'])
            jt_label = joint_map.get(ex['jt'], ex['jt'])
            pp_label = ex['pp']
            sub = f"{mg} • {mod_label}"
            ex_desc = f"{pp_label} movement targeting {mg}. Modality: {mod_label}. Joint mechanics: {jt_label}."
            target_muscles = [mg]
            if ex['ulc']:
                target_muscles.append(f"{ex['ulc']} Body")

            plan_exercises.append(
                WorkoutPlanExercise(
                    plan=plan,
                    order=idx,
                    title=ex['name'],
                    subtitle=sub,
                    target_muscles=target_muscles,
                    description=ex_desc,
                    time_seconds=time_per_ex,
                )
            )

        WorkoutPlanExercise.objects.bulk_create(plan_exercises)


def reverse_resistance_planner(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('workout', '0010_fix_userstreak_longest_streak_default'),
    ]

    operations = [
        migrations.RunPython(seed_resistance_training_planner, reverse_resistance_planner),
    ]

