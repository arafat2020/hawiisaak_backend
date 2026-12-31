"""Build the free New to Fitness plans (Gym + Home) from the beginner exercises in the catalog."""
from django.core.management.base import BaseCommand
from django.db import transaction

from workout import unified_dataset as ud
from workout.models import Category, Workout, WorkoutPlan, WorkoutPlanDay, WorkoutPlanExercise

# Days of the 4-day cycle: (split, focus)
DAYS = [
    ('Push', 'Chest, Shoulders, Triceps'),
    ('Pull', 'Back, Biceps, Forearms'),
    ('Legs', 'Legs, Core & Cardio'),
    ('Rest', 'Recovery'),
]
HOME_EQUIPMENT = {'body weight', 'dumbbell', 'kettlebell'}
MODALITY_BY_EQUIPMENT = {
    'barbell': 'Free Weights', 'dumbbell': 'Free Weights', 'kettlebell': 'Free Weights',
    'weighted': 'Free Weights', 'cable': 'Cables', 'leverage machine': 'Machines',
    'smith machine': 'Machines', 'sled machine': 'Machines', 'body weight': 'Bodyweight',
}


def split_for(rec):
    if rec['body_part'] in ('upper legs', 'lower legs', 'waist', 'cardio'):
        return 'Legs'
    if rec['body_part'] in ('back', 'lower arms') or rec['target'] in ('biceps', 'forearms'):
        return 'Pull'
    return 'Push'


PLAN_CFG = {
    'gym': dict(title='Resistance Training - Full Body Split Program',
                description='Comprehensive 4-Day Cycle Resistance Training Program covering Day 1 Push, '
                            'Day 2 Pull, Day 3 Legs & Core, with Day 4 Rest & Recovery.',
                goal='muscle_gain', eq_note='Free Weights & Machines', category='Strength & Weights'),
    'home': dict(title='Home / Minimal Equipment - Full Body Split Program',
                 description='Comprehensive 4-Day Cycle Home / Minimal Equipment Program covering Day 1 Push, '
                             'Day 2 Pull, Day 3 Legs & Core, with Day 4 Rest & Recovery.',
                 goal='general_fitness', eq_note='Dumbbells & Bodyweight', category='Home Workout'),
}


class Command(BaseCommand):
    help = 'Create/refresh the two free New to Fitness plans from every beginner exercise in the catalog.'

    @transaction.atomic
    def handle(self, *args, **options):
        beginners = [r for r in ud.load_unified() if r['difficulty'] == 'beginner']
        workouts = {w.external_id: w for w in Workout.objects.filter(is_active=True)
                    .exclude(external_id__isnull=True)}
        if any(r['id'] not in workouts for r in beginners):
            self.stderr.write('Catalog not loaded. Run: python manage.py load_unified_dataset')
            return

        for loc, cfg in PLAN_CFG.items():
            # Gym has every beginner exercise; Home only those needing home equipment.
            chosen = [r for r in beginners if loc == 'gym' or r['equipment'] in HOME_EQUIPMENT]
            plan = (WorkoutPlan.objects.filter(program='new_to_fitness', location=loc).order_by('id').first()
                    or WorkoutPlan.objects.filter(title__iexact=cfg['title']).first())
            cat = Category.objects.filter(name__iexact=cfg['category']).first()
            fields = dict(program='new_to_fitness', location=loc, level='beginner', goal=cfg['goal'],
                          description=cfg['description'], equipment_note=cfg['eq_note'], is_active=True, is_retired=False,
                          min_session_duration=20, max_session_duration=45, min_days_per_week=3,
                          max_days_per_week=4, estimated_calories=210, category=cat)
            if plan is None:
                plan = WorkoutPlan.objects.create(title=cfg['title'], **fields)
            else:
                for k, v in fields.items():
                    setattr(plan, k, v)
                plan.save()

            plan.exercises.all().delete()
            to_create, total_seconds = [], 0
            for n, (split, focus) in enumerate(DAYS, 1):
                is_rest = split == 'Rest'
                day, _ = WorkoutPlanDay.objects.update_or_create(
                    plan=plan, day_number=n,
                    defaults=dict(day_name=f'Day {n}', split_name=split,
                                  title=f"Day {n}: {'Rest / Recovery' if is_rest else split}",
                                  focus=focus, is_rest_day=is_rest,
                                  rest_note=focus if is_rest else '', order=n))
                for r in sorted((r for r in chosen if split_for(r) == split),
                                key=lambda r: (r['body_part'], r['target'], r['name'])):
                    w = workouts[r['id']]
                    section = r['hykx_section'].title()
                    group = r['target'].title()
                    modality = MODALITY_BY_EQUIPMENT.get(r['equipment'], r['equipment'].title())
                    secs = 60 if 'plank' in r['name'] else 45
                    total_seconds += secs
                    to_create.append(WorkoutPlanExercise(
                        plan=plan, plan_day=day, workout=w, order=len(to_create) + 1, title=w.title,
                        subtitle=f"{group} \u2022 {modality}",
                        target_muscles=[group, f"{section} Body"],
                        description=r['description']['en'], time_seconds=secs, day_number=n,
                        day_name=split, muscle_group=group, difficulty_level='Beginner', ulc=section,
                        movement_pattern='' if split == 'Legs' else split, modality=modality, joint=''))
            WorkoutPlanDay.objects.filter(plan=plan, day_number__gt=len(DAYS)).delete()
            WorkoutPlanExercise.objects.bulk_create(to_create)
            plan.total_time_seconds = total_seconds + 60 * len(DAYS)
            plan.image_url = to_create[0].workout.image_url  # cover from the dataset, not a stock photo
            plan.save(update_fields=['total_time_seconds', 'image_url'])
            self.stdout.write(self.style.SUCCESS(
                f"[{loc}] plan #{plan.id} '{plan.title}': {len(DAYS)} days, {len(to_create)} exercises"))
