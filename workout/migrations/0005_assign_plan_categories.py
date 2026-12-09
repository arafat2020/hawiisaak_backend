from django.db import migrations


def assign_plan_categories(apps, schema_editor):
    WorkoutPlan = apps.get_model('workout', 'WorkoutPlan')
    Category = apps.get_model('workout', 'Category')

    bw = Category.objects.filter(name__icontains='Body Weight').first()
    db = Category.objects.filter(name__icontains='Dumbbell').first()
    cardio = Category.objects.filter(name__icontains='Cardio').first()

    if bw:
        WorkoutPlan.objects.filter(
            title__in=['Bodyweight Burn', 'Core Crusher', 'Leg Day Power'],
            category__isnull=True
        ).update(category=bw)
    if db:
        WorkoutPlan.objects.filter(
            title='Upper Body Blast',
            category__isnull=True
        ).update(category=db)
    if cardio:
        WorkoutPlan.objects.filter(
            title='Morning Energizer',
            category__isnull=True
        ).update(category=cardio)


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('workout', '0004_userstreak_longest_streak_personalrecord'),
    ]

    operations = [
        migrations.RunPython(assign_plan_categories, reverse_func),
    ]
