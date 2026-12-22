"""
Build / read helpers for the single unified HYKX exercise dataset
(resources/unified/exercises.unified.json).

Sources merged:
  * OLD  resources/exercises-dataset-main/data/exercises.json   (Gym visual, GIF)
  * NEW  resources/vitalanimations_4k/VA.json                   (Vital Animations, MP4)
  * resources/bespoke_workout_plans.xlsx   -> New to Fitness plan membership
  * resources/resist_train_planner.xls     -> U/L/C, push/pull, joint, modality, level

Only the standard library plus xlrd (already a project dependency) is used.
"""
import csv
import json
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict
from datetime import datetime, timezone

from django.conf import settings

RESOURCES = settings.BASE_DIR / 'resources'
OLD_JSON = RESOURCES / 'exercises-dataset-main' / 'data' / 'exercises.json'
OLD_DIR = RESOURCES / 'exercises-dataset-main'
NEW_JSON = RESOURCES / 'vitalanimations_4k' / 'VA.json'
NEW_DIR = RESOURCES / 'vitalanimations_4k'
BESPOKE_XLSX = RESOURCES / 'bespoke_workout_plans.xlsx'
PLANNER_XLS = RESOURCES / 'resist_train_planner.xls'
OUT_DIR = RESOURCES / 'unified'
UNIFIED_JSON = OUT_DIR / 'exercises.unified.json'

OLD_ATTRIBUTION = '\u00a9 Gym visual \u2014 https://gymvisual.com/'
NEW_ATTRIBUTION = '\u00a9 Vital Animations'

# URL prefixes served by hawiisaac/urls.py
OLD_URL_PREFIX = '/dataset-media/'
NEW_URL_PREFIX = '/vital-media/'

# ---------------------------------------------------------------------------
# Name normalisation
# ---------------------------------------------------------------------------
_SYN = {
    'tricep': 'triceps', 'bicep': 'biceps', 'db': 'dumbbell', 'bb': 'barbell',
    'lever': 'machine', 'dumbell': 'dumbbell', 'alternate': 'alternating',
    'touchers': 'touch', 'crunches': 'crunch', 'raises': 'raise', 'curls': 'curl',
    'presses': 'press', 'rows': 'row', 'dips': 'dip', 'squats': 'squat',
    'lunges': 'lunge', 'planks': 'plank', 'extensions': 'extension',
}
_STOP = {'w', 'with', 'the', 'from', 'of', 'a', 'and', 'on', 'to', 'male', 'female'}


def name_key(name):
    """Strict key: word set after normalisation (bracket words are kept)."""
    s = (name or '').lower().replace('-', ' ').replace('/', ' ')
    s = re.sub(r'[^a-z0-9 ]', ' ', s)
    return frozenset(_SYN.get(w, w) for w in s.split() if w not in _STOP)


def jaccard(a, b):
    return len(a & b) / len(a | b) if (a | b) else 0.0


PLANNER_MUSCLE = {
    'Abdominals - Lower': ('waist', 'abs'), 'Abdominals - Obliques': ('waist', 'abs'),
    'Abdominals - Total': ('waist', 'abs'), 'Abdominals - Upper': ('waist', 'abs'),
    'Legs - Quadriceps': ('upper legs', 'quads'), 'Legs - Hamstrings': ('upper legs', 'hamstrings'),
    'Calves - Gastrocnemius': ('lower legs', 'calves'), 'Calves - Soleus': ('lower legs', 'calves'),
    'Biceps': ('upper arms', 'biceps'), 'Triceps': ('upper arms', 'triceps'),
    'Chest - Pectoralis': ('chest', 'pectorals'), 'Shoulders - Delts/Traps': ('shoulders', 'delts'),
    'Shoulders - Rotator Cuff': ('shoulders', 'delts'), 'Back - Latissimus Dorsi': ('back', 'lats'),
    'Back - Lat.Dorsi/Rhomboids': ('back', 'upper back'), 'Lower Back - Erector Spinae': ('waist', 'spine'),
}

# Reviewed plan-exercise -> catalog-name decisions (bespoke_workout_plans.xlsx).
# value = (catalog exercise name, is_substitute).  Substitutes are listed in
# plan_gaps.csv so the client can approve them.
PLAN_OVERRIDES = {
    'chest press': ('lever chest press', False),
    'cable external rotation': ('cable standing shoulder external rotation', False),
    'forward lean dips': ('chest dip', False),
    'assisted dips': ('assisted kneeling chest dip', False),
    'assisted pull-up': ('assisted pull-up', False),
    'lat pulldown': ('cable lat pulldown full range of motion', False),
    'alternating heel touch': ('alternate heel touchers', False),
    'cross crunch': ('cross body crunch', False),
    'calf press': ('lever calf press', False),
    'dumbbell alternating shoulder press': ('dumbbell seated alternating press', True),
    'alternating dumbbell curl': ('dumbbell alternating biceps curl', False),
    'alternating hammer curl': ('dumbbell seated alternating hammer curl', True),
    'side-plank (from knees)': ('side plank', True),
    'calf raise - seated': ('dumbbell seated calf raise', True),
    'back raise': ('hyperextension', True),
}

# ---------------------------------------------------------------------------
# Vocabularies
# ---------------------------------------------------------------------------
MUSCLE_CANON = {
    'quadriceps': 'quads', 'shoulders': 'delts', 'trapezius': 'traps', 'chest': 'pectorals',
    'abdominals': 'abs', 'biceps brachii': 'biceps', 'latissimus dorsi': 'lats',
}
MUSCLE_GROUP = {
    'pectorals': 'chest', 'delts': 'shoulders', 'abs': 'core', 'serratus anterior': 'core',
    'upper back': 'back', 'lats': 'back', 'traps': 'back', 'spine': 'back',
    'adductors': 'hips', 'abductors': 'hips', 'cardiovascular system': 'cardio',
}
EQUIPMENT_CANON = {'resistance band': 'band'}
SECTION_BY_BODY_PART = {
    'upper arms': 'upper', 'shoulders': 'upper', 'chest': 'upper', 'back': 'upper',
    'lower arms': 'upper', 'neck': 'upper', 'upper legs': 'lower', 'lower legs': 'lower',
    'waist': 'core', 'cardio': 'cardio',
}
SECTION_BY_ULC = {'upper': 'upper', 'lower': 'lower', 'core': 'core'}
MODALITY = {'FW': 'free_weight', 'C': 'cable', 'M': 'machine'}
MOVEMENT = {'push': 'push', 'pull': 'pull', 'static': 'static'}
JOINT = {'m': 'multi', 's': 'single'}


def canon_muscle(m):
    m = (m or '').strip().lower()
    return MUSCLE_CANON.get(m, m)


def canon_equipment(e):
    e = re.sub(r'\s*\(.*?\)', '', (e or 'body weight')).strip().lower()
    return EQUIPMENT_CANON.get(e, e)


# ---------------------------------------------------------------------------
# Spreadsheet readers (stdlib .xlsx + xlrd .xls)
# ---------------------------------------------------------------------------
_NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def _col_index(ref):
    letters = re.match(r'[A-Z]+', ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_xlsx(path):
    """Return {sheet name: [row lists]} using only the standard library."""
    out = OrderedDict()
    with zipfile.ZipFile(path) as z:
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            root = ET.fromstring(z.read('xl/sharedStrings.xml'))
            for si in root.findall('m:si', _NS):
                shared.append(''.join(t.text or '' for t in si.iter('{%s}t' % _NS['m'])))
        wb = ET.fromstring(z.read('xl/workbook.xml'))
        rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        rid_to_target = {r.get('Id'): r.get('Target') for r in rels}
        for sh in wb.find('m:sheets', _NS):
            rid = sh.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
            target = rid_to_target[rid].lstrip('/')
            target = target if target.startswith('xl/') else 'xl/' + target
            sheet = ET.fromstring(z.read(target))
            rows = []
            for row in sheet.find('m:sheetData', _NS):
                cells = {}
                for c in row:
                    idx = _col_index(c.get('r'))
                    v = c.find('m:v', _NS)
                    t = c.get('t')
                    if t == 's' and v is not None:
                        val = shared[int(v.text)]
                    elif t == 'inlineStr':
                        val = ''.join(x.text or '' for x in c.iter('{%s}t' % _NS['m']))
                    else:
                        val = v.text if v is not None else ''
                    cells[idx] = val
                width = (max(cells) + 1) if cells else 0
                rows.append([cells.get(i, '') for i in range(width)])
            out[sh.get('name')] = rows
    return out


def read_bespoke():
    """Return (plan_guide rows, exercise rows) from bespoke_workout_plans.xlsx."""
    sheets = read_xlsx(BESPOKE_XLSX)
    guide = [dict(plan=r[0], schedule=r[1], workout_day=r[2], focus=r[3])
             for r in sheets['Plan Guide'][1:] if r and r[0]]
    exercises = []
    for r in sheets['Workout Exercises'][1:]:
        if not r or not r[0]:
            continue
        r = (r + [''] * 8)[:8]
        plan_name, day, pos = r[0].split('|')
        exercises.append(dict(
            id=r[0], plan=plan_name, day=day, position=int(pos), muscle_group=r[1],
            exercise=r[2].strip(), level=r[3], ulc=r[4], pp=r[5], modality=r[6], joint=r[7],
        ))
    return guide, apply_proposed_fixes(exercises)


def read_planner():
    import xlrd
    sh = xlrd.open_workbook(str(PLANNER_XLS)).sheet_by_index(0)
    rows = []
    started = False
    for i in range(sh.nrows):
        r = sh.row_values(i)
        if not started:
            started = r[:3] == ['ID', 'Muscle Group', 'Exercise']
            continue
        if r[2]:
            rows.append(dict(muscle_group=r[1], exercise=str(r[2]).strip(), level=r[3],
                             ulc=r[4], pp=r[5], modality=r[6], joint=r[7]))
    return rows


# ---------------------------------------------------------------------------
# PROPOSED plan fixes (NOT yet approved by the client).
# The sheet has (a) a "Legs" day made of 9 core rows + 1 calf row and (b) gym-only
# equipment in the Home plan.  These replacements keep the sheet untouched and are
# applied on top of it; each one is listed in plan_gaps.csv as `proposed_fix` so the
# client can approve/reject.  Set APPLY_PROPOSED_PLAN_FIXES = False to get the sheet as-is.
# ---------------------------------------------------------------------------
APPLY_PROPOSED_PLAN_FIXES = True
_LEG = dict(ulc='Lower', pp='Push', modality='FW', joint='M', level='Beginner')


def _legs_fixes(prefix, calf):
    return {
        f'{prefix}|Legs|01': dict(exercise='Dumbbell Goblet Squat', catalog='dumbbell goblet squat',
                                  muscle_group='Legs - Quadriceps', **_LEG),
        f'{prefix}|Legs|02': dict(exercise='Dumbbell Lunge', catalog='dumbbell lunge',
                                  muscle_group='Legs - Quadriceps', **dict(_LEG, level='Intermediate')),
        f'{prefix}|Legs|03': dict(exercise='Dumbbell Romanian Deadlift', catalog='dumbbell romanian deadlift',
                                  muscle_group='Legs - Hamstrings', **dict(_LEG, pp='Pull', level='Intermediate')),
        f'{prefix}|Legs|04': dict(exercise='Glute Bridge', catalog='low glute bridge on floor',
                                  muscle_group='Legs - Glutes', **dict(_LEG, pp='Pull')),
        f'{prefix}|Legs|05': dict(exercise='Dumbbell Step-Up', catalog='dumbbell step-up',
                                  muscle_group='Legs - Quadriceps', **_LEG),
        f'{prefix}|Legs|06': calf,
        # keep four of the original core rows after the leg work
        f'{prefix}|Legs|07': dict(copy=f'{prefix}|Legs|01'),   # Reverse Crunch
        f'{prefix}|Legs|08': dict(copy=f'{prefix}|Legs|05'),   # Front Plank (from toes)
        f'{prefix}|Legs|09': dict(copy=f'{prefix}|Legs|02'),   # Alternating Heel Touch
        f'{prefix}|Legs|10': dict(copy=f'{prefix}|Legs|09'),   # Crunch
    }


_HOME = 'Home / Minimal Equipment'
PROPOSED_PLAN_FIXES = {
    **_legs_fixes('Resistance', dict(copy='Resistance|Legs|10')),          # Calf Press (machine, gym plan)
    **_legs_fixes(_HOME, dict(exercise='Standing Calf Raise', catalog='bodyweight standing calf raise',
                              muscle_group='Calves - Gastrocnemius', **dict(_LEG, modality='FW', joint='S'))),
    f'{_HOME}|Push|02': dict(exercise='Push-Up', catalog='push-up', muscle_group='Chest - Pectoralis',
                             ulc='Upper', pp='Push', modality='FW', joint='M', level='Beginner'),
    f'{_HOME}|Push|08': dict(exercise='Triceps Dips on Floor', catalog='triceps dips floor', muscle_group='Triceps',
                             ulc='Upper', pp='Push', modality='FW', joint='S', level='Beginner'),
    f'{_HOME}|Pull|01': dict(exercise='Bodyweight Standing Row', catalog='bodyweight standing row',
                             muscle_group='Back - Latissimus Dorsi', ulc='Upper', pp='Pull', modality='FW',
                             joint='M', level='Beginner'),
    f'{_HOME}|Pull|04': dict(exercise='Dumbbell One-Arm Bent-Over Row', catalog='dumbbell one arm bent-over row',
                             muscle_group='Back - Lat.Dorsi/Rhomboids', ulc='Upper', pp='Pull', modality='FW',
                             joint='M', level='Intermediate'),
    f'{_HOME}|Pull|08': dict(exercise='Dumbbell Biceps Curl', catalog='dumbbell biceps curl', muscle_group='Biceps',
                             ulc='Upper', pp='Pull', modality='FW', joint='S', level='Beginner'),
}


def apply_proposed_fixes(rows):
    """Return rows with PROPOSED_PLAN_FIXES applied (originals kept under row['original'])."""
    if not APPLY_PROPOSED_PLAN_FIXES:
        return rows
    by_id = {r['id']: r for r in rows}
    out = []
    for r in rows:
        fix = PROPOSED_PLAN_FIXES.get(r['id'])
        if not fix:
            out.append(r)
            continue
        if 'copy' in fix:
            src = by_id[fix['copy']]
            new = dict(src, id=r['id'], position=r['position'])
        else:
            new = dict(r, **{k: v for k, v in fix.items()})
        new['original'] = r['exercise']
        if new['exercise'] != r['exercise']:
            new['proposed_fix'] = True
        out.append(new)
    return out


PLAN_KEY = {'Resistance': 'gym', 'Resistance Training': 'gym', 'Home / Minimal Equipment': 'home'}
DAY_KEY = {'Push': 'push', 'Pull': 'pull', 'Legs': 'legs'}


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def _exists(base, rel):
    return bool(rel) and os.path.exists(os.path.join(str(base), rel))


def _steps_text(steps):
    return ' '.join(s.strip() for s in steps)


# Client rule: the unified file contains ONLY records from the two client datasets.
# No planner-only / spreadsheet-only stubs and no guessed difficulty.
ALLOW_NON_DATASET_RECORDS = False
INFER_DIFFICULTY = False


def _level_inferred(equipment):
    return 'beginner' if equipment in {'body weight', 'band', 'assisted'} else 'intermediate'


def build():
    """Return (records, review_rows, gap_rows, stats)."""
    old = json.load(open(OLD_JSON, encoding='utf-8'))
    new = json.load(open(NEW_JSON, encoding='utf-8'))
    guide, bespoke = read_bespoke()
    planner = read_planner()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Stable ids across re-runs
    id_map_path = OUT_DIR / 'id_map.json'
    id_map = json.load(open(id_map_path)) if id_map_path.exists() else {}
    next_n = max([int(v[2:]) for v in id_map.values()] or [0]) + 1

    def hx(source, source_id):
        nonlocal next_n
        k = f'{source}:{source_id}'
        if k not in id_map:
            id_map[k] = f'HX{next_n:04d}'
            next_n += 1
        return id_map[k]

    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    records, by_key, by_name = [], {}, {}
    dropped_dupes = []

    # 1. OLD as base (drop exact-duplicate names, keep first)
    for e in old:
        nm = e['name'].strip().lower().replace('\u0432\u00b0', '\u00b0')
        if nm in by_name:
            dropped_dupes.append((e['id'], e['name']))
            continue
        target = canon_muscle(e.get('target'))
        steps_en = (e.get('instruction_steps') or {}).get('en') or []
        eq = canon_equipment(e.get('equipment'))
        bp = (e.get('body_part') or e.get('category') or '').strip().lower()
        gif = (e.get('gif_url') or '').strip()
        img = (e.get('image') or '').strip()
        rec = OrderedDict(
            id=hx('gymvisual', e['id']), source='gymvisual', source_id=e['id'], alt_source=None,
            name=nm, category=bp, body_part=bp,
            hykx_section=SECTION_BY_BODY_PART.get(bp, 'upper'),
            exercise_type='stretching' if 'stretch' in nm else ('cardio' if bp == 'cardio' else 'strength'),
            equipment=eq, modality=None, target=target,
            muscle_group=MUSCLE_GROUP.get(target, target),
            secondary_muscles=[canon_muscle(m) for m in (e.get('secondary_muscles') or []) if m],
            difficulty=None, movement_type=None, joint_type=None,
            description={'en': ''},
            instructions=e.get('instructions') or {},
            instruction_steps=e.get('instruction_steps') or {},
            i18n_status={lang: 'original' for lang in (e.get('instruction_steps') or {})},
            media=OrderedDict(
                primary='gif' if _exists(OLD_DIR, gif) else None,
                video=OrderedDict([('480', None), ('1080', None), ('4k', None)]),
                gif=(OLD_URL_PREFIX + gif) if _exists(OLD_DIR, gif) else None,
                thumbnail=(OLD_URL_PREFIX + img) if _exists(OLD_DIR, img) else None,
                source='gymvisual'),
            image=img or None, gif_url=gif or None, media_id=e.get('media_id'),
            plans=[], is_free=False, review_flags=[],
            attribution=OLD_ATTRIBUTION, created_at=e.get('created_at') or now,
        )
        if not steps_en:
            rec['review_flags'].append('no_steps')
        records.append(rec)
        by_name[nm] = rec
        by_key.setdefault(name_key(nm), rec)

    # 2. NEW: merge into OLD twin on strict exact name, else add
    review, merged, added = [], 0, 0
    lenient_old = [(name_key(r['name']), r) for r in records if r['source'] == 'gymvisual']
    for e in new:
        nm = e['name'].strip().lower()
        key = name_key(nm)
        twin = by_key.get(key)
        dup_renamed = False
        if twin is not None and twin['source'] != 'gymvisual':
            # same name already claimed by another NEW/bespoke record -> keep both, make the name unique
            n = 2
            while f'{nm} v. {n}' in by_name:
                n += 1
            nm, dup_renamed = f'{nm} v. {n}', True
            key, twin = name_key(nm), None
        eq = canon_equipment(e.get('equipment'))
        target = canon_muscle(e.get('target'))
        bp = e['bodyPart'].strip().lower()
        vid = {}
        for res in ('480', '1080', '4k'):
            rel = f"{res}/{e['exerciseId']}.mp4"
            vid[res] = (NEW_URL_PREFIX + rel) if _exists(NEW_DIR, rel) else None
        media_new = OrderedDict(
            primary='video' if any(vid.values()) else None,
            video=OrderedDict([('480', vid['480']), ('1080', vid['1080']), ('4k', vid['4k'])]),
            gif=None, thumbnail=None, source='vital')
        flags = []
        if not vid['480']:
            flags.append('no_480')
        if not vid['4k']:
            flags.append('missing_4k')
        steps = e.get('instructions') or []
        desc = ' '.join(e.get('description') or []).strip()
        fields = dict(
            difficulty=e.get('difficulty'), exercise_type=e.get('category') or 'strength',
            equipment=eq, target=target, muscle_group=MUSCLE_GROUP.get(target, target),
            secondary_muscles=[canon_muscle(m) for m in (e.get('secondaryMuscles') or []) if m],
            description={'en': desc},
        )
        if twin is not None and twin['source'] == 'gymvisual':
            merged += 1
            if twin['name'] in by_name and by_name[twin['name']] is twin:
                del by_name[twin['name']]
            if nm not in by_name or by_name[nm] is twin:
                twin['name'] = nm
            twin['alt_source'] = {'source': 'gymvisual', 'source_id': twin['source_id']}
            twin['source'], twin['source_id'] = 'vital', e['exerciseId']
            twin.update(fields)
            twin['body_part'] = twin['category'] = bp if bp else twin['body_part']
            twin['instructions'] = dict(twin['instructions'], en=_steps_text(steps))
            twin['instruction_steps'] = dict(twin['instruction_steps'], en=steps)
            twin['i18n_status'] = {lang: ('original' if lang == 'en' else 'stale')
                                   for lang in twin['instruction_steps']}
            old_thumb = twin['media']['thumbnail']
            old_gif = twin['media']['gif']
            media_new['gif'] = old_gif
            media_new['thumbnail'] = old_thumb
            twin['media'] = media_new
            twin['attribution'] = NEW_ATTRIBUTION + (' / ' + OLD_ATTRIBUTION if old_thumb else '')
            twin['review_flags'] = sorted(set(twin['review_flags'] + flags + ['merged_vital_gymvisual']))
            by_name[nm] = twin
            by_key[key] = twin
            continue
        added += 1
        rec = OrderedDict(
            id=hx('vital', e['exerciseId']), source='vital', source_id=e['exerciseId'], alt_source=None,
            name=nm, category=bp, body_part=bp, hykx_section=SECTION_BY_BODY_PART.get(bp, 'upper'),
            exercise_type=fields['exercise_type'], equipment=eq, modality=None, target=target,
            muscle_group=fields['muscle_group'], secondary_muscles=fields['secondary_muscles'],
            difficulty=fields['difficulty'], movement_type=None, joint_type=None,
            description=fields['description'],
            instructions={'en': _steps_text(steps)}, instruction_steps={'en': steps},
            i18n_status={'en': 'original'}, media=media_new, image=None, gif_url=None, media_id=None,
            plans=[], is_free=False,
            review_flags=flags + ['no_thumbnail'] + (['duplicate_name_renamed'] if dup_renamed else []),
            attribution=NEW_ATTRIBUTION, created_at=now,
        )
        # near-duplicate candidates for human review
        best = max(((jaccard(key, k), r['name']) for k, r in lenient_old), default=(0, None))
        if best[0] >= 0.75:
            rec['review_flags'].append('possible_duplicate_of_old')
            review.append((rec['id'], nm, best[1], round(best[0], 2)))
        records.append(rec)
        by_name[nm] = rec
        by_key[key] = rec

    # 3. Spreadsheet enrichment (planner, then bespoke) - strict name match
    def enrich(rec, row, flag):
        sec = SECTION_BY_ULC.get(str(row['ulc']).strip().lower())
        if sec:
            rec['hykx_section'] = sec
        pp = MOVEMENT.get(str(row['pp']).strip().lower())
        if pp:
            rec['movement_type'] = pp
        jt = JOINT.get(str(row['joint']).strip().lower())
        if jt:
            rec['joint_type'] = jt
        md = MODALITY.get(str(row['modality']).strip())
        if md:
            rec['modality'] = md
        if not rec['difficulty']:
            lv = str(row['level']).strip().lower()
            if lv in ('beginner', 'intermediate', 'advanced'):
                rec['difficulty'] = lv
        if flag not in rec['review_flags']:
            rec['review_flags'].append(flag)

    planner_added = 0
    for row in planner:
        key = name_key(row['exercise'])
        rec = by_key.get(key)
        if rec:
            enrich(rec, row, 'classified_by_planner')
            continue
        # Planner-only exercise: keep it in the one dataset (no media yet, flagged for the client)
        nm = row['exercise'].strip().lower()
        if nm in by_name or not ALLOW_NON_DATASET_RECORDS:
            continue
        mg = row['muscle_group']
        bp, tgt = PLANNER_MUSCLE.get(mg, ('back', 'upper back'))
        mod = row['modality']
        if mod == 'C':
            eq = 'cable'
        elif mod == 'M':
            eq = 'leverage machine'
        else:
            eq = next((e for e in ('barbell', 'dumbbell', 'medicine ball', 'kettlebell', 'ez barbell', 'band')
                       if e.split()[0] in nm), 'body weight')
        rec = OrderedDict(
            id=hx('planner', re.sub(r'[^a-z0-9]+', '-', nm).strip('-')), source='planner',
            source_id=re.sub(r'[^a-z0-9]+', '-', nm).strip('-'), alt_source=None,
            name=nm, category=bp, body_part=bp, hykx_section=SECTION_BY_BODY_PART.get(bp, 'upper'),
            exercise_type='strength', equipment=eq, modality=None, target=tgt,
            muscle_group=MUSCLE_GROUP.get(tgt, tgt), secondary_muscles=[], difficulty=None,
            movement_type=None, joint_type=None, description={'en': ''}, instructions={'en': ''},
            instruction_steps={'en': []}, i18n_status={'en': 'missing'},
            media=OrderedDict(primary=None, video=OrderedDict([('480', None), ('1080', None), ('4k', None)]),
                              gif=None, thumbnail=None, source=None),
            image=None, gif_url=None, media_id=None, plans=[], is_free=False,
            review_flags=['no_media', 'no_steps', 'planner_only'], attribution='', created_at=now)
        records.append(rec)
        by_name[nm] = rec
        by_key[key] = rec
        planner_added += 1
        enrich(rec, row, 'classified_by_planner')

    # 4. Bespoke plans -> membership; create bespoke-only records when nothing matches
    gaps, plan_created = [], 0
    for row in bespoke:
        nm = row['exercise'].strip()
        lk = nm.lower()
        rec, how = by_key.get(name_key(nm)), 'exact'
        if row.get('catalog'):
            rec = by_name.get(row['catalog'])
            how = 'proposed_fix'
            if rec is None:
                raise RuntimeError(f'Proposed fix target not found: {row["catalog"]!r}')
        elif (rec is None or rec['source'] == 'planner') and lk in PLAN_OVERRIDES:
            target_name, is_sub = PLAN_OVERRIDES[lk]
            rec = by_name.get(target_name) or by_key.get(name_key(target_name))
            how = 'substitute' if is_sub else 'reviewed_match'
            if rec is None:
                raise RuntimeError(f'Override target not found: {target_name!r} for {nm!r}')
        if rec is None and not ALLOW_NON_DATASET_RECORDS:
            gaps.append((row['id'], nm, 'not_in_client_datasets', '', '',
                         'no matching exercise in the 2 client datasets - plan row skipped'))
            continue
        if rec is None:
            how = 'bespoke_only'
            bid = hx('bespoke', re.sub(r'[^a-z0-9]+', '-', lk).strip('-'))
            mod = MODALITY.get(row['modality'], None)
            rec = OrderedDict(
                id=bid, source='bespoke', source_id=re.sub(r'[^a-z0-9]+', '-', lk).strip('-'), alt_source=None,
                name=lk, category='waist' if row['ulc'] == 'Core' else 'back', body_part='waist' if row['ulc'] == 'Core' else 'back',
                hykx_section=SECTION_BY_ULC.get(row['ulc'].lower(), 'upper'), exercise_type='strength',
                equipment='body weight', modality=mod, target='abs' if row['ulc'] == 'Core' else 'upper back',
                muscle_group='core' if row['ulc'] == 'Core' else 'back', secondary_muscles=[],
                difficulty=None, movement_type=None, joint_type=None, description={'en': ''},
                instructions={'en': ''}, instruction_steps={'en': []}, i18n_status={'en': 'missing'},
                media=OrderedDict(primary=None, video=OrderedDict([('480', None), ('1080', None), ('4k', None)]),
                                  gif=None, thumbnail=None, source=None),
                image=None, gif_url=None, media_id=None, plans=[], is_free=False,
                review_flags=['no_media', 'no_steps'], attribution='', created_at=now)
            records.append(rec)
            by_name[lk] = rec
            by_key[name_key(nm)] = rec
            plan_created += 1
        enrich(rec, row, 'classified_by_bespoke')
        plan_key = PLAN_KEY[row['plan']]
        day_key = DAY_KEY[row['day']]
        rec['plans'].append(OrderedDict(program='new_to_fitness', plan=plan_key, day=day_key,
                                        position=row['position'], plan_exercise=nm))
        rec['is_free'] = True
        if any(p['plan'] == plan_key for p in rec['plans'][:-1]):
            raise RuntimeError(f'{rec["name"]!r} appears twice in plan {plan_key}: check PLAN_OVERRIDES')
        if how in ('substitute', 'reviewed_match', 'proposed_fix') and f'plan_{how}' not in rec['review_flags']:
            rec['review_flags'].append(f'plan_{how}')
        if how not in ('exact', 'proposed_fix') or not any(rec['media']['video'].values()) and not rec['media']['gif']:
            gaps.append((row['id'], nm, how, rec['id'], rec['name'],
                         'no media' if not (any(rec['media']['video'].values()) or rec['media']['gif']) else ''))

    # Known content issues for the client (not auto-fixed)
    for plan_name in ('Resistance', _HOME):
        legs = [r for r in bespoke if r['day'] == 'Legs' and r['plan'] == plan_name]
        core_in_legs = sum(1 for r in legs if r['ulc'] == 'Core')
        if core_in_legs > len(legs) / 2:
            gaps.append((f'{plan_name}|Legs', 'Legs day', 'content_issue', '', '',
                         f'{core_in_legs} of {len(legs)} Legs-day rows are Core; no quad/hamstring/glute exercises'))
    for r in bespoke:
        if r['plan'].startswith('Home') and re.search(r'barbell|assisted|cable|machine', r['exercise'], re.I):
            gaps.append((r['id'], r['exercise'], 'content_issue', '', '', 'Home plan uses gym equipment'))
    # Proposed (unapproved) replacements applied on top of the client's sheet
    for r in bespoke:
        if r.get('original') and r['original'] != r['exercise']:
            gaps.append((r['id'], r['original'], 'replaced_by_proposal', '', r['exercise'],
                         'PROPOSED fix - awaiting client approval'))

    # 5. Final normalisation: difficulty fallback, ids sorted
    for rec in records:
        if not rec['difficulty'] and INFER_DIFFICULTY:
            rec['difficulty'] = _level_inferred(rec['equipment'])
            rec['review_flags'].append('difficulty_inferred')
        if not rec['media']['primary'] and not rec['media']['gif'] and not any(rec['media']['video'].values()):
            if 'no_media' not in rec['review_flags']:
                rec['review_flags'].append('no_media')
        elif not any(rec['media']['video'].values()):
            rec['review_flags'].append('no_hd_media')
        if any(rec['media']['video'].values()):
            rec['media']['primary'] = 'video'
        elif rec['media']['gif']:
            rec['media']['primary'] = 'gif'
        rec['review_flags'] = sorted(set(rec['review_flags']))
    records.sort(key=lambda r: r['id'])

    stats = OrderedDict(
        total=len(records), from_old=len(old), dropped_old_duplicates=len(dropped_dupes),
        from_new=len(new), new_merged_into_old=merged, new_added=added, bespoke_only_created=plan_created, planner_only_added=planner_added,
        by_source=dict(Counter(r['source'] for r in records)),
        by_section=dict(Counter(r['hykx_section'] for r in records)),
        by_primary_media=dict(Counter(str(r['media']['primary']) for r in records)),
        in_new_to_fitness=sum(1 for r in records if r['is_free']),
        plan_rows=len(bespoke), possible_duplicates=len(review),
    )
    json.dump(id_map, open(OUT_DIR / 'id_map.json', 'w'), indent=1, sort_keys=True)
    return records, review, gaps, dropped_dupes, stats


def write_outputs(records, review, gaps, dropped, stats):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(UNIFIED_JSON, 'w', encoding='utf-8') as fp:
        json.dump(records, fp, ensure_ascii=False, indent=2)
    with open(OUT_DIR / 'match_review.csv', 'w', newline='', encoding='utf-8') as fp:
        w = csv.writer(fp)
        w.writerow(['new_id', 'new_name', 'closest_old_name', 'word_overlap'])
        w.writerows(review)
    with open(OUT_DIR / 'plan_gaps.csv', 'w', newline='', encoding='utf-8') as fp:
        w = csv.writer(fp)
        w.writerow(['plan_row_id', 'plan_exercise', 'status', 'catalog_id', 'catalog_name', 'note'])
        w.writerows(gaps)
    with open(OUT_DIR / 'dropped_duplicates.csv', 'w', newline='', encoding='utf-8') as fp:
        w = csv.writer(fp)
        w.writerow(['old_id', 'name'])
        w.writerows(dropped)
    json.dump(stats, open(OUT_DIR / 'build_stats.json', 'w'), indent=2)


def load_unified():
    with open(UNIFIED_JSON, encoding='utf-8') as fp:
        return json.load(fp)
