"""Build the free New to Fitness plans (Gym + Home) from bespoke_workout_plans.xlsx,
linking every plan exercise to the unified catalog (Workout.external_id)."""
from django.core.management.base import BaseCommand
from django.db import transaction

from workout import unified_dataset as ud
from workout.models import Category, Workout, WorkoutPlan, WorkoutPlanDay, WorkoutPlanExercise

MODALITY_LABEL = {'FW': 'Free Weights', 'C': 'Cables', 'M': 'Machines'}
JOINT_LABEL = {'M': 'Multi-Joint (Compound)', 'S': 'Single-Joint (Isolation)'}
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
    help = 'Create/refresh the two free New to Fitness plans from the bespoke spreadsheet + unified catalog.'

    @transaction.atomic
    def handle(self, *args, **options):
        guide, rows = ud.read_bespoke()
        records = ud.load_unified()
        member = {}
        for rec in records:
            for p in rec['plans']:
                member[(p['plan'], p['day'], p['position'])] = rec['id']
        workouts = {w.external_id: w for w in Workout.objects.exclude(external_id__isnull=True)}
        if not workouts:
            self.stderr.write('Catalog not loaded. Run: python manage.py load_unified_dataset')
            return

        for loc, cfg in PLAN_CFG.items():
            plan = (WorkoutPlan.objects.filter(program='new_to_fitness', location=loc, is_active=True).first()
                    or WorkoutPlan.objects.filter(title__iexact=cfg['title']).first())
            cat = Category.objects.filter(name__iexact=cfg['category']).first()
            plan_rows = [r for r in rows if ud.PLAN_KEY[r['plan']] == loc]
            fields = dict(program='new_to_fitness', location=loc, level='beginner', goal=cfg['goal'],
                          description=cfg['description'], equipment_note=cfg['eq_note'], is_active=True,
                          min_session_duration=20, max_session_duration=45, min_days_per_week=3,
                          max_days_per_week=4, estimated_calories=210, category=cat)
            if plan is None:
                plan = WorkoutPlan.objects.create(title=cfg['title'], **fields)
            else:
                for k, v in fields.items():
                    setattr(plan, k, v)
                plan.save()

            # Days from the Plan Guide sheet (plan name is "Resistance Training" / "Home / Minimal Equipment" / "Both plans")
            wanted = {'gym': 'Resistance Training', 'home': 'Home / Minimal Equipment'}[loc]
            days = {}
            for g in guide:
                if g['plan'] not in (wanted, 'Both plans'):
                    continue
                n = int(g['schedule'].split()[-1])
                is_rest = g['workout_day'].lower() == 'rest'
                title = f"Day {n}: {'Rest / Recovery' if is_rest else g['workout_day']}"
                d, _ = WorkoutPlanDay.objects.update_or_create(
                    plan=plan, day_number=n,
                    defaults=dict(day_name=f'Day {n}', split_name=g['workout_day'], title=title,
                                  focus=g['focus'], is_rest_day=is_rest,
                                  rest_note=g['focus'] if is_rest else '', order=n))
                days[g['workout_day']] = d
            WorkoutPlanDay.objects.filter(plan=plan).exclude(day_number__in=[d.day_number for d in days.values()]).delete()

            plan.exercises.all().delete()
            to_create, order, total_seconds, missing = [], 0, 0, []
            for r in sorted(plan_rows, key=lambda x: (days[x['day']].day_number, x['position'])):
                order += 1
                ext = member.get((loc, ud.DAY_KEY[r['day']], r['position']))
                w = workouts.get(ext)
                if w is None:
                    missing.append(r['exercise'])
                mod = MODALITY_LABEL.get(r['modality'], r['modality'])
                jt = JOINT_LABEL.get(r['joint'], r['joint'])
                secs = 60 if 'plank' in r['exercise'].lower() else 45
                total_seconds += secs
                to_create.append(WorkoutPlanExercise(
                    plan=plan, plan_day=days[r['day']], workout=w, order=order, title=r['exercise'],
                    subtitle=f"{r['muscle_group']} \u2022 {mod}",
                    target_muscles=[r['muscle_group'], f"{r['ulc']} Body"],
                    description=f"{r['pp']} movement targeting {r['muscle_group']}. Modality: {mod}. Mechanics: {jt}.",
                    time_seconds=secs, day_number=days[r['day']].day_number, day_name=r['day'],
                    muscle_group=r['muscle_group'], difficulty_level=r['level'], ulc=r['ulc'],
                    movement_pattern=r['pp'], modality=mod, joint=jt))
            WorkoutPlanExercise.objects.bulk_create(to_create)
            plan.total_time_seconds = total_seconds + 60 * len(days)
            plan.save(update_fields=['total_time_seconds'])
            self.stdout.write(self.style.SUCCESS(
                f"[{loc}] plan #{plan.id} '{plan.title}': {len(days)} days, {len(to_create)} exercises, "
                f"{len(to_create) - len(missing)} linked to catalog"))
            if missing:
                self.stdout.write(self.style.WARNING(f'  not linked: {missing}'))
