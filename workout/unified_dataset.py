"""
Build / read helpers for the HYKX exercise catalog (resources/unified/exercises.unified.json).

The only source is resources/vitalanimations_4k/VA.json (Vital Animations).
Thumbnails are still frames of the videos, in resources/vitalanimations_4k/thumbnails/.
"""
import json
import os
import re
from collections import Counter

from django.conf import settings

RESOURCES = settings.BASE_DIR / 'resources'
SOURCE_DIR = RESOURCES / 'vitalanimations_4k'
SOURCE_JSON = SOURCE_DIR / 'VA.json'
OUT_DIR = RESOURCES / 'unified'
UNIFIED_JSON = OUT_DIR / 'exercises.unified.json'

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


def build():
    """Return (records, stats): one record per VA.json exercise."""
    source = json.load(open(SOURCE_JSON, encoding='utf-8'))
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Stable HX ids across re-runs
    id_map_path = OUT_DIR / 'id_map.json'
    id_map = json.load(open(id_map_path)) if id_map_path.exists() else {}
    next_n = max([int(v[2:]) for v in id_map.values()] or [0]) + 1

    records, names = [], set()
    for e in source:
        key = f"vital:{e['exerciseId']}"
        if key not in id_map:
            id_map[key] = f'HX{next_n:04d}'
            next_n += 1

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
            'id': id_map[key], 'source': 'vital', 'source_id': e['exerciseId'], 'name': name,
            'body_part': body_part, 'hykx_section': SECTION_BY_BODY_PART.get(body_part, 'upper'),
            'exercise_type': e.get('category') or 'strength', 'equipment': equipment, 'target': target,
            'muscle_group': MUSCLE_GROUP.get(target, target),
            'secondary_muscles': [m.strip().lower() for m in (e.get('secondaryMuscles') or []) if m],
            'difficulty': difficulty,
            'description': {'en': ' '.join(e.get('description') or []).strip()},
            'instruction_steps': {'en': e.get('instructions') or []},
            'media': {'video': videos, 'thumbnail': _media_url(f"thumbnails/{e['exerciseId']}.jpg")},
            'is_free': difficulty == 'beginner',  # every beginner exercise is in New to Fitness
            'attribution': ATTRIBUTION,
        })

    json.dump(id_map, open(id_map_path, 'w'), indent=1, sort_keys=True)
    stats = {
        'total': len(records),
        'by_difficulty': dict(Counter(r['difficulty'] for r in records)),
        'by_section': dict(Counter(r['hykx_section'] for r in records)),
        'in_new_to_fitness': sum(r['is_free'] for r in records),
        'missing_thumbnail': sum(not r['media']['thumbnail'] for r in records),
        'missing_video': {res: sum(not r['media']['video'][res] for r in records) for res in ('480', '1080', '4k')},
    }
    return records, stats


def write_outputs(records, stats):
    with open(UNIFIED_JSON, 'w', encoding='utf-8') as fp:
        json.dump(records, fp, ensure_ascii=False, indent=2)
    json.dump(stats, open(OUT_DIR / 'build_stats.json', 'w'), indent=2)


def load_unified():
    with open(UNIFIED_JSON, encoding='utf-8') as fp:
        return json.load(fp)
