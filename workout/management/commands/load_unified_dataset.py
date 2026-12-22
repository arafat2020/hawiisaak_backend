"""Load resources/unified/exercises.unified.json into Workout / WorkoutStep / Equipment."""
import re

from django.core.management.base import BaseCommand
from django.db import transaction

from workout import unified_dataset as ud
from workout.image_catalog import pick_equipment_network_image, pick_workout_network_image
from workout.models import Category, Equipment, Workout, WorkoutPlanExercise, WorkoutStep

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
EQUIPMENT_ALIAS = {
    'body weight': 'Bodyweight', 'barbell': 'Barbell', 'ez barbell': 'Barbell', 'olympic barbell': 'Barbell',
    'trap bar': 'Barbell', 'dumbbell': 'Dumbbell', 'cable': 'Cable', 'leverage machine': 'Machine',
    'smith machine': 'Machine', 'sled machine': 'Machine', 'elliptical machine': 'Machine',
    'stationary bike': 'Machine', 'stepmill machine': 'Machine', 'skierg machine': 'Machine',
    'upper body ergometer': 'Machine', 'assisted': 'Machine', 'hammer': 'Machine',
}
HOME_EQUIPMENT = {
    'body weight', 'dumbbell', 'band', 'resistance band', 'kettlebell', 'stability ball',
    'wheel roller', 'bosu ball', 'medicine ball', 'roller', 'rope',
}
LEVEL = {'beginner': 'beginner', 'intermediate': 'intermediate', 'advanced': 'hard'}


def display_title(name):
    return re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), name.strip())


class Command(BaseCommand):
    help = 'Load the unified exercise catalog (exercises.unified.json) into the database (idempotent).'

    @transaction.atomic
    def handle(self, *args, **options):
        if not ud.UNIFIED_JSON.exists():
            self.stderr.write('Missing unified file. Run: python manage.py build_unified_dataset')
            return
        records = ud.load_unified()

        cats = {}
        for name, (slug, region, icon) in CATEGORY_DEFAULTS.items():
            c = Category.objects.filter(name__iexact=name).first()
            if not c:
                c = Category.objects.create(name=name, slug=slug, body_region=region, icon=icon)
            cats[name] = c
        eq_cache = {e.title.lower(): e for e in Equipment.objects.all()}

        def equipment_obj(raw):
            canon = EQUIPMENT_ALIAS.get(raw, raw.title())
            e = eq_cache.get(canon.lower())
            if not e:
                e = Equipment.objects.create(title=canon, description=f'{canon} training equipment.',
                                             image_url=pick_equipment_network_image(canon))
                eq_cache[canon.lower()] = e
            return e

        by_ext = {w.external_id: w for w in Workout.objects.exclude(external_id__isnull=True)}
        by_title, by_key = {}, {}
        for w in Workout.objects.filter(external_id__isnull=True).order_by('-id'):
            by_title[w.title.strip().lower()] = w   # lowest id wins (iterated descending)
            by_key[ud.name_key(w.title)] = w

        created = updated = backfilled = 0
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
            video_url = vids.get('480') or vids.get('1080') or media.get('gif') or ''
            video_hd = vids.get('1080') or vids.get('4k') or ''
            thumb = media.get('thumbnail') or ''
            image_url = thumb or pick_workout_network_image(title=title, muscle_group=' '.join(muscles),
                                                            body_region=cat.body_region)
            is_plank = 'plank' in r['name'] or 'hold' in r['name']
            steps = (r['instruction_steps'] or {}).get('en') or []

            w = by_ext.get(r['id'])
            if w is None:
                w = by_title.pop(title.lower(), None) or by_key.get(ud.name_key(title))
                if w is not None:
                    by_key.pop(ud.name_key(w.title), None)
                    by_title.pop(w.title.strip().lower(), None)
                    w.title = title
                    backfilled += 1
            is_new = w is None
            if is_new:
                w = Workout(title=title, duration_minutes=15, calories=120, is_active=True,
                            sets='3' if is_plank else '3-4', reps='30s-60s' if is_plank else '10-12',
                            rest='45s' if is_plank else '60s')
            w.external_id = r['id']
            w.source = r['source']
            w.hykx_section = section
            w.exercise_type = r['exercise_type'] or ''
            w.exercise_description = (r['description'] or {}).get('en', '')
            w.level = LEVEL.get(r['difficulty'] or 'beginner', 'intermediate')
            w.flag = 'home' if eq_raw in HOME_EQUIPMENT else 'gym'
            w.target_muscles = muscles
            w.category = cat
            w.video_url = video_url
            w.video_url_hd = video_hd
            w.video_url_480 = vids.get('480') or ''
            w.video_url_4k = vids.get('4k') or ''
            w.image_url = image_url
            w.movement_type = r['movement_type'] or ''
            w.joint_type = r['joint_type'] or ''
            w.modality = r['modality'] or ''
            w.attribution = r['attribution'] or ''
            w.is_free = bool(r['is_free'])
            w.save()
            w.equipment.add(equipment_obj(eq_raw))

            if steps:
                current = list(w.steps.order_by('order').values_list('description', flat=True))
                if current != steps:
                    w.steps.all().delete()
                    WorkoutStep.objects.bulk_create(
                        [WorkoutStep(workout=w, order=i, description=d) for i, d in enumerate(steps, 1)])
            created += is_new
            updated += not is_new

        # Retire legacy duplicates: rows without an external_id whose name matches a catalog record.
        # Plan rows are re-pointed to the catalog row; the legacy row is only deactivated (history kept).
        catalog = {}
        for w in Workout.objects.exclude(external_id__isnull=True).order_by('-id'):
            catalog[ud.name_key(w.title)] = w
        retired = 0
        for legacy in Workout.objects.filter(external_id__isnull=True, is_active=True):
            target_w = catalog.get(ud.name_key(legacy.title.replace('\u0412\u00b0', '\u00b0')))
            if target_w is None:
                continue
            WorkoutPlanExercise.objects.filter(workout=legacy).update(workout=target_w)
            legacy.is_active = False
            legacy.save(update_fields=['is_active'])
            retired += 1
        remaining = Workout.objects.filter(external_id__isnull=True, is_active=True).count()

        self.stdout.write(self.style.SUCCESS(
            f'Retired {retired} legacy duplicate rows; {remaining} active rows are not part of the dataset '
            f'(hand-made app content such as yoga/mobility/demo).'))
        self.stdout.write(self.style.SUCCESS(
            f'Unified catalog loaded: {len(records)} records ({created} created, {updated} updated, '
            f'{backfilled} existing rows adopted by title).'))
