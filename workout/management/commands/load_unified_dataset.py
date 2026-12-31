"""Load resources/vitalanimations_4k/VA.json into Workout / WorkoutStep / Equipment."""
import re

from django.core.management.base import BaseCommand
from django.db import transaction

from workout import unified_dataset as ud
from workout.equipment_catalog import EQUIPMENT
from workout.image_catalog import pick_equipment_network_image, pick_workout_network_image
from workout.models import Category, Equipment, Workout, WorkoutPlan, WorkoutPlanExercise, WorkoutStep

BODY_PART_CATEGORY = {
    'chest': 'Chest', 'shoulders': 'Shoulders', 'neck': 'Shoulders', 'back': 'Back',
    'upper arms': 'Arms', 'lower arms': 'Arms', 'upper legs': 'Legs', 'lower legs': 'Legs', 'waist': 'Core',
}
SECTION_CATEGORY = {'lower': 'Legs', 'core': 'Core', 'cardio': 'Legs'}
CATEGORY_DEFAULTS = {
    'Chest': ('chest', 'upper_body', 'body-chest'), 'Shoulders': ('shoulders', 'upper_body', 'body-shoulders'),
    'Back': ('back', 'upper_body', 'body-back'), 'Arms': ('arms', 'upper_body', 'body-arms'),
    'Legs': ('legs', 'lower_body', 'body-legs'), 'Core': ('core', 'core', 'body-core'),
}
HOME_EQUIPMENT = {
    'body weight', 'dumbbell', 'band', 'resistance band', 'kettlebell', 'stability ball',
    'wheel roller', 'bosu ball', 'medicine ball', 'roller', 'rope',
}
LEVEL = {'beginner': 'beginner', 'intermediate': 'intermediate', 'advanced': 'hard'}


def display_title(name):
    return re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), name.strip())


class Command(BaseCommand):
    help = 'Load the VA.json exercise catalog into the database and hide all other exercises (idempotent).'

    @transaction.atomic
    def handle(self, *args, **options):
        records = ud.load_unified()

        cats = {}
        for name, (slug, region, icon) in CATEGORY_DEFAULTS.items():
            c = Category.objects.filter(name__iexact=name).first()
            if not c:
                c = Category.objects.create(name=name, slug=slug, body_region=region, icon=icon)
            cats[name] = c
        eq_cache = {e.title.lower(): e for e in Equipment.objects.all()}

        def equipment_obj(raw, picture):
            canon, _, description = EQUIPMENT.get(raw, (raw.title(), '', f'{raw.title()} training equipment.'))
            e = eq_cache.get(canon.lower())
            if not e:
                e = Equipment.objects.create(title=canon, description=description,
                                             image_url=pick_equipment_network_image(canon))
                eq_cache[canon.lower()] = e
            elif e.description != description:
                e.description = description
                e.save(update_fields=['description'])
            if picture:  # the dataset picture wins over uploads and stock photos
                if e.image or e.image_url != picture:
                    e.image, e.image_url = None, picture
                    e.save(update_fields=['image', 'image_url'])
            return e

        by_ext = {w.external_id: w for w in Workout.objects.exclude(external_id__isnull=True)}
        by_title = {}
        for w in Workout.objects.filter(external_id__isnull=True).order_by('-id'):
            by_title[ud_name(w.title)] = w   # lowest id wins (iterated descending)

        created = updated = 0
        for r in records:
            title = display_title(r['name'])
            section = r['hykx_section']
            cat_name = SECTION_CATEGORY.get(section) or BODY_PART_CATEGORY.get(r['body_part'], 'Back')
            cat = cats[cat_name]
            target = (r['target'] or '').title()
            muscles = [m for m in dict.fromkeys([target] + [m.title() for m in r['secondary_muscles']]) if m] or [cat.name]
            eq_raw = r['equipment']
            media = r['media']
            vids = media['video']
            video_url = vids.get('480') or vids.get('1080') or ''
            video_hd = vids.get('1080') or vids.get('4k') or ''
            thumb = media.get('thumbnail') or ''
            image_url = thumb or pick_workout_network_image(title=title, muscle_group=' '.join(muscles),
                                                            body_region=cat.body_region)
            is_plank = 'plank' in r['name'] or 'hold' in r['name']
            steps = (r['instruction_steps'] or {}).get('en') or []

            w = by_ext.get(r['id'])
            if w is None:
                w = by_title.pop(ud_name(title), None)
                if w is not None:
                    w.title = title
            is_new = w is None
            if is_new:
                w = Workout(title=title, duration_minutes=15, calories=120, is_active=True,
                            sets='3' if is_plank else '3-4', reps='30s-60s' if is_plank else '10-12',
                            rest='45s' if is_plank else '60s')
            w.external_id = r['id']
            w.is_active = True
            w.is_retired = False
            w.source = r['source']
            w.hykx_section = section
            w.exercise_type = r['exercise_type'] or ''
            w.exercise_description = (r['description'] or {}).get('en', '')
            w.level = LEVEL.get(r['difficulty'] or 'beginner', 'intermediate')
            w.flag = 'home' if eq_raw in HOME_EQUIPMENT else 'gym'
            w.target_muscles = muscles
            w.muscle_images = r['muscle_images']
            w.category = cat
            w.video_url = video_url
            w.video_url_hd = video_hd
            w.video_url_480 = vids.get('480') or ''
            w.video_url_4k = vids.get('4k') or ''
            w.image_url = image_url
            w.image = w.video = None  # old uploads would override the dataset media
            w.movement_type = w.joint_type = w.modality = ''
            w.attribution = r['attribution'] or ''
            w.is_free = bool(r['is_free'])
            w.save()
            w.equipment.set([equipment_obj(eq_raw, r['equipment_image'])])

            if steps:
                current = list(w.steps.order_by('order').values_list('description', flat=True))
                if current != steps:
                    w.steps.all().delete()
                    WorkoutStep.objects.bulk_create(
                        [WorkoutStep(workout=w, order=i, description=d) for i, d in enumerate(steps, 1)])
            created += is_new
            updated += not is_new

        # VA.json is the whole catalog: hide every other exercise. Rows are only deactivated,
        # so users' logs, sessions and bookmarks are kept.
        catalog_ids = [r['id'] for r in records]
        # Plan rows pointing at an old copy of a catalog exercise move to the catalog row.
        catalog = {ud_name(w.title): w for w in Workout.objects.filter(external_id__in=catalog_ids)}
        for old in Workout.objects.exclude(external_id__in=catalog_ids):
            match = catalog.get(ud_name(old.title))
            if match:
                WorkoutPlanExercise.objects.filter(workout=old).update(workout=match)
        retired = Workout.objects.exclude(external_id__in=catalog_ids).filter(is_active=True).update(is_active=False)

        # Plans that still use anything outside the catalog are hidden too.
        stale = [
            p.id for p in WorkoutPlan.objects.filter(is_active=True)
            if not p.exercises.exists()
            or p.exercises.exclude(workout__is_active=True, workout__external_id__in=catalog_ids).exists()
        ]
        WorkoutPlan.objects.filter(id__in=stale).update(is_active=False)

        # Retire what is left over, so admin lists show the dataset too.
        Workout.objects.exclude(external_id__in=catalog_ids).update(is_retired=True)
        WorkoutPlan.objects.filter(is_active=False).update(is_retired=True)
        WorkoutPlan.objects.filter(is_active=True).update(is_retired=False)
        used_equipment = Equipment.objects.filter(workouts__external_id__in=catalog_ids).values('id')
        Equipment.objects.filter(id__in=used_equipment).update(is_retired=False)
        Equipment.objects.exclude(id__in=used_equipment).update(is_retired=True)
        used_categories = Category.objects.filter(workouts__external_id__in=catalog_ids).values('id')
        Category.objects.filter(id__in=used_categories).update(is_retired=False)
        Category.objects.exclude(id__in=used_categories).update(is_retired=True)

        self.stdout.write(self.style.SUCCESS(
            f'Catalog loaded: {len(records)} exercises ({created} created, {updated} updated). '
            f'Deactivated {retired} other exercises and {len(stale)} plans. '
            f'Now run: python manage.py load_new_to_fitness_plans'))


def ud_name(title):
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', title.lower()).split())
