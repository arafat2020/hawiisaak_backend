"""
Read helpers for the HYKX exercise catalog: resources/vitalanimations_4k/VA.json (Vital Animations).

VA.json is the only dataset. Next to it: videos, thumbnails/ (still frames of the videos),
muscles/ (target muscle pictures) and equipments/ (equipment pictures).
"""
import json
import os
import re

from django.conf import settings

RESOURCES = settings.BASE_DIR / 'resources'
SOURCE_DIR = RESOURCES / 'vitalanimations_4k'
SOURCE_JSON = SOURCE_DIR / 'VA.json'

ATTRIBUTION = '\u00a9 Vital Animations'
URL_PREFIX = '/vital-media/'  # served by hawiisaac/urls.py

MUSCLE_GROUP = {
    'pectorals': 'chest', 'delts': 'shoulders', 'abs': 'core', 'serratus anterior': 'core',
    'upper back': 'back', 'lats': 'back', 'traps': 'back', 'spine': 'back',
    'adductors': 'hips', 'abductors': 'hips', 'cardiovascular system': 'cardio',
}
SECTION_BY_BODY_PART = {
    'upper arms': 'upper', 'shoulders': 'upper', 'chest': 'upper', 'back': 'upper',
    'lower arms': 'upper', 'neck': 'upper', 'upper legs': 'lower', 'lower legs': 'lower',
    'waist': 'core', 'cardio': 'cardio',
}


def _media_url(rel):
    return URL_PREFIX + rel if os.path.exists(SOURCE_DIR / rel) else None


def _muscle_images(e):
    """[{muscle, role, image}] for the pictures VA.json assigns, one entry per picture."""
    pictures = e.get('targetMuscleImages') or {}
    out = []
    for role, rels in (('primary', [pictures.get('primary')]), ('secondary', pictures.get('secondary') or [])):
        for rel in filter(None, rels):
            url = _media_url(rel)
            if url:
                out.append({'muscle': os.path.splitext(os.path.basename(rel))[0], 'role': role, 'image': url})
    return out


def load_unified():
    """One record per VA.json exercise."""
    with open(SOURCE_JSON, encoding='utf-8') as fp:
        source = json.load(fp)

    records, names = [], set()
    for e in source:
        name = base = e['name'].strip().lower()
        n = 2
        while name in names:
            name, n = f'{base} v. {n}', n + 1
        names.add(name)

        equipment = re.sub(r'\s*\(.*?\)', '', e.get('equipment') or 'body weight').strip().lower()
        target = (e.get('target') or '').strip().lower()
        body_part = e['bodyPart'].strip().lower()
        videos = {res: _media_url(f"{res}/{e['exerciseId']}.mp4") for res in ('480', '1080', '4k')}
        difficulty = e.get('difficulty')
        records.append({
            'id': e['hxId'], 'source': 'vital', 'source_id': e['exerciseId'], 'name': name,
            'body_part': body_part, 'hykx_section': SECTION_BY_BODY_PART.get(body_part, 'upper'),
            'exercise_type': e.get('category') or 'strength', 'equipment': equipment, 'target': target,
            'muscle_group': MUSCLE_GROUP.get(target, target),
            'secondary_muscles': [m.strip().lower() for m in (e.get('secondaryMuscles') or []) if m],
            'difficulty': difficulty,
            'muscle_images': _muscle_images(e),
            'equipment_image': _media_url(e['equipmentImage']) if e.get('equipmentImage') else None,
            'description': {'en': ' '.join(e.get('description') or []).strip()},
            'instruction_steps': {'en': e.get('instructions') or []},
            'media': {'video': videos, 'thumbnail': _media_url(f"thumbnails/{e['exerciseId']}.jpg")},
            'is_free': difficulty == 'beginner',  # every beginner exercise is in New to Fitness
            'attribution': ATTRIBUTION,
        })

    return records
