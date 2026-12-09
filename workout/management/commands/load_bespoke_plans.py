import importlib
from django.core.management.base import BaseCommand
from workout.models import WorkoutPlan, WorkoutPlanDay, WorkoutPlanExercise, Workout, Category


class Command(BaseCommand):
    help = 'Load all bespoke workout plans, schedule days, and exercises from resources/bespoke_workout_plans.xlsx'

    def handle(self, *args, **options):
        self.stdout.write("Loading bespoke workout plans, schedule days, and exercises...")

        mig14 = importlib.import_module('workout.migrations.0014_seed_bespoke_workout_plans')
        from django.apps import apps
        mig14.seed_bespoke_workout_plans(apps, None)

        mig16 = importlib.import_module('workout.migrations.0016_seed_bespoke_plan_days_and_metadata')
        mig16.seed_plan_days_and_metadata(apps, None)

        plan_count = WorkoutPlan.objects.filter(is_active=True).count()
        workout_count = Workout.objects.filter(is_active=True).count()
        day_count = WorkoutPlanDay.objects.count()
        ex_count = WorkoutPlanExercise.objects.count()

        self.stdout.write(self.style.SUCCESS(
            f"Successfully loaded bespoke plans! Total active plans: {plan_count}, "
            f"Total schedule days: {day_count}, Total exercises in catalog: {workout_count}, "
            f"Total plan exercise mappings: {ex_count}."
        ))

        self.stdout.write("\nBespoke Plans & Schedules:")
        for p in WorkoutPlan.objects.filter(
            title__iregex=r'Resistance Training|Home / Minimal Equipment'
        ):
            self.stdout.write(f"\n  Plan [{p.id}] {p.title} (Goal={p.goal}, Loc={p.location}):")
            for d in p.plan_days.all():
                ex_c = d.exercises.count()
                rest_tag = " [REST DAY]" if d.is_rest_day else f" ({ex_c} exercises)"
                self.stdout.write(f"    - Day {d.day_number}: {d.split_name}{rest_tag} - Focus: {d.focus}")


