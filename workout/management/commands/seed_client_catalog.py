import os
import zipfile
import xml.etree.ElementTree as ET
from django.core.management.base import BaseCommand
from django.conf import settings


#path of the files 

from workout.models import (
    Category,
    Equipment,
    Workout,
    WorkoutStep,
    WorkoutPlan,
    WorkoutPlanDay,
    WorkoutPlanExercise,
)
from workout.image_catalog import (
    pick_category_network_image,
    pick_equipment_network_image,
    pick_plan_network_image,
    pick_workout_network_image,
)

ULC_TO_REGION = {
    'upper': 'upper_body',
    'lower': 'lower_body',
    'core': 'core',
}

MUSCLE_GROUP_CATEGORY = {
    'Chest - Pectoralis': ('Chest', 'upper_body', ['Chest', 'Pectoralis']),
    'Shoulders - Delts/Traps': ('Shoulders', 'upper_body', ['Shoulders', 'Deltoids', 'Trapezius']),
    'Shoulders - Rotator Cuff': ('Shoulders', 'upper_body', ['Shoulders', 'Rotator Cuff']),
    'Triceps': ('Arms', 'upper_body', ['Triceps', 'Arms']),
    'Biceps': ('Arms', 'upper_body', ['Biceps', 'Arms']),
    'Back - Latissimus Dorsi': ('Back', 'upper_body', ['Back', 'Latissimus Dorsi']),
    'Back - Lat.Dorsi/Rhomboids': ('Back', 'upper_body', ['Back', 'Rhomboids', 'Latissimus Dorsi']),
    'Lower Back - Erector Spinae': ('Core', 'core', ['Lower Back', 'Erector Spinae', 'Core']),
    'Abdominals - Lower': ('Core', 'core', ['Lower Abs', 'Abdominals', 'Core']),
    'Abdominals - Upper': ('Core', 'core', ['Upper Abs', 'Abdominals', 'Core']),
    'Abdominals - Obliques': ('Core', 'core', ['Obliques', 'Abdominals', 'Core']),
    'Abdominals - Total': ('Core', 'core', ['Abdominals', 'Core']),
    'Calves - Gastrocnemius': ('Legs', 'lower_body', ['Calves', 'Gastrocnemius']),
    'Calves - Soleus': ('Legs', 'lower_body', ['Calves', 'Soleus']),
    'Legs - Quadriceps': ('Legs', 'lower_body', ['Quads', 'Glutes', 'Hamstrings']),
    'Legs - Hamstrings': ('Legs', 'lower_body', ['Hamstrings', 'Glutes']),
}

MODALITY_LABELS = {'FW': 'free weights', 'C': 'cables', 'M': 'machine'}
JOINT_LABELS = {'M': 'compound', 'S': 'isolation'}


def _parse_bespoke_xlsx(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    rows = []
    ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as z:
        ss = []
        if 'xl/sharedStrings.xml' in z.namelist():
            sroot = ET.fromstring(z.read('xl/sharedStrings.xml'))
            for si in sroot.findall('s:si', ns):
                ss.append(''.join(t.text or '' for t in si.findall('.//s:t', ns)))
        s2 = ET.fromstring(z.read('xl/worksheets/sheet2.xml'))
        raw_rows = []
        for row in s2.findall('.//s:row', ns):
            vals = []
            for c in row.findall('s:c', ns):
                t = c.attrib.get('t')
                if t == 'inlineStr':
                    vals.append(''.join(x.text or '' for x in c.findall('.//s:t', ns)).strip())
                else:
                    v = c.find('s:v', ns)
                    if v is None or v.text is None:
                        vals.append('')
                    elif t == 's':
                        vals.append(ss[int(v.text)].strip())
                    else:
                        vals.append(v.text.strip())
            if any(vals):
                raw_rows.append(vals)
        for vals in raw_rows[1:]:
            if len(vals) >= 8 and vals[2]:
                rows.append({
                    'id': vals[0],
                    'muscle_group': vals[1],
                    'exercise': vals[2],
                    'level': vals[3],
                    'ulc': vals[4],
                    'pp': vals[5],
                    'modality': vals[6],
                    'joint': vals[7],
                })
    return rows


def _parse_resist_train_xls(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    try:
        import xlrd
    except ImportError:
        return []
    wb = xlrd.open_workbook(path)
    if 'Exercise List' not in wb.sheet_names():
        return []
    sh = wb.sheet_by_name('Exercise List')
    rows = []
    for r in range(19, sh.nrows):
        mg = str(sh.cell_value(r, 1)).strip()
        name = str(sh.cell_value(r, 2)).strip()
        lvl = str(sh.cell_value(r, 3)).strip()
        ulc = str(sh.cell_value(r, 4)).strip()
        pp = str(sh.cell_value(r, 5)).strip()
        mod = str(sh.cell_value(r, 6)).strip()
        jt = str(sh.cell_value(r, 7)).strip()
        if name and mg:
            rows.append({
                'muscle_group': mg,
                'exercise': name,
                'level': lvl,
                'ulc': ulc,
                'pp': pp,
                'modality': mod,
                'joint': jt,
            })
    return rows


class Command(BaseCommand):
    help = (
        'Reconcile workout data accuracy from resources/bespoke_workout_plans.xlsx and '
        'resources/resist_train_planner.xls and seed verified network image URLs across all models.'
    )

    def handle(self, *args, **options):
        base_dir = settings.BASE_DIR
        resources_dir = os.path.join(base_dir, 'resources')
        bespoke_path = os.path.join(resources_dir, 'bespoke_workout_plans.xlsx')
        xls_path = os.path.join(resources_dir, 'resist_train_planner.xls')

        bespoke_rows = _parse_bespoke_xlsx(bespoke_path)
        xls_rows = _parse_resist_train_xls(xls_path)

        # 1. Ensure canonical Categories with accurate body_region and network image_url
        canonical_cats = [
            ('Chest', 'chest', 'upper_body', 'body-chest'),
            ('Shoulders', 'shoulders', 'upper_body', 'body-shoulders'),
            ('Back', 'back', 'upper_body', 'body-back'),
            ('Arms', 'arms', 'upper_body', 'body-arms'),
            ('Legs', 'legs', 'lower_body', 'body-legs'),
            ('Core', 'core', 'core', 'body-core'),
        ]
        cat_map = {}
        for name, slug, region, icon in canonical_cats:
            cat = Category.objects.filter(name__iexact=name).first()
            if not cat:
                cat = Category.objects.create(
                    name=name,
                    slug=slug,
                    body_region=region,
                    icon=icon,
                    image_url=pick_category_network_image(name, region),
                )
            else:
                cat.body_region = region
                if not cat.slug:
                    cat.slug = slug
                if not cat.icon:
                    cat.icon = icon
                cat.image_url = pick_category_network_image(cat.name, region)
                cat.save()
            cat_map[name] = cat

        # Backfill image_url on all other existing categories
        for cat in Category.objects.all():
            if not cat.image_url:
                cat.image_url = pick_category_network_image(cat.name, cat.body_region or '')
                cat.save(update_fields=['image_url'])

        # 2. Ensure Equipment records have network image_url
        eq_map = {}
        for eq_name in ['Barbell', 'Dumbbell', 'Cable', 'Machine', 'Bodyweight']:
            eq = Equipment.objects.filter(title__iexact=eq_name).first()
            if not eq:
                eq = Equipment.objects.create(
                    title=eq_name,
                    description=f'{eq_name} resistance training equipment.',
                    image_url=pick_equipment_network_image(eq_name),
                )
            eq_map[eq_name] = eq

        for eq in Equipment.objects.all():
            if not eq.image_url:
                eq.image_url = pick_equipment_network_image(eq.title)
                eq.save(update_fields=['image_url'])

        # 3. Reconcile & seed ALL exercises from bespoke_workout_plans.xlsx + resist_train_planner.xls
        combined = {}
        for row in bespoke_rows + xls_rows:
            key = row['exercise'].strip().lower()
            if key not in combined:
                combined[key] = row

        created_workouts = 0
        updated_workouts = 0
        for _, row in combined.items():
            title = row['exercise'].strip()
            mg = row['muscle_group'].strip()
            ulc_region = ULC_TO_REGION.get(row['ulc'].strip().lower(), 'upper_body')
            cat_name, mapped_region, muscles = MUSCLE_GROUP_CATEGORY.get(
                mg,
                (
                    'Core' if ulc_region == 'core' else ('Legs' if ulc_region == 'lower_body' else 'Chest'),
                    ulc_region,
                    [mg],
                ),
            )
            # Trust spreadsheet U/L/C column as authoritative body region
            final_region = ulc_region
            if final_region == 'core':
                cat_obj = cat_map['Core']
            elif final_region == 'lower_body':
                cat_obj = cat_map['Legs']
            else:
                cat_obj = cat_map.get(cat_name, cat_map['Chest'])

            lvl_raw = (row.get('level') or 'beginner').strip().lower()
            lvl = 'intermediate' if 'inter' in lvl_raw else ('hard' if 'adv' in lvl_raw else 'beginner')
            mod = (row.get('modality') or 'FW').strip()
            jt = (row.get('joint') or 'M').strip()
            pp = (row.get('pp') or 'Push').strip()

            is_plank = 'plank' in title.lower()
            sets_val = '3' if is_plank else '3-4'
            reps_val = '30s-60s' if is_plank else ('8-12' if lvl != 'beginner' else '10-12')
            rest_val = '45s' if is_plank else '60s'
            flag_val = 'home' if (mod == 'FW' and 'barbell' not in title.lower()) else 'gym'
            img_url = pick_workout_network_image(title=title, muscle_group=mg, body_region=final_region)

            workout = Workout.objects.filter(title__iexact=title).first()
            if not workout:
                workout = Workout.objects.create(
                    title=title,
                    image_url=img_url,
                    duration_minutes=15,
                    level=lvl,
                    flag=flag_val,
                    sets=sets_val,
                    reps=reps_val,
                    rest=rest_val,
                    target_muscles=muscles,
                    category=cat_obj,
                    calories=120,
                    is_active=True,
                )
                created_workouts += 1
            else:
                workout.category = cat_obj
                workout.target_muscles = muscles
                workout.level = lvl
                workout.sets = workout.sets or sets_val
                workout.reps = workout.reps or reps_val
                workout.rest = workout.rest or rest_val
                workout.image_url = img_url
                workout.is_active = True
                workout.save()
                updated_workouts += 1

            # Ensure equipment link
            if not workout.equipment.exists():
                t_low = title.lower()
                if 'barbell' in t_low:
                    workout.equipment.add(eq_map['Barbell'])
                elif 'dumbbell' in t_low or 'arnold' in t_low:
                    workout.equipment.add(eq_map['Dumbbell'])
                elif mod == 'C' or 'cable' in t_low:
                    workout.equipment.add(eq_map['Cable'])
                elif mod == 'M' or 'machine' in t_low or ('press' in t_low and 'leg' in t_low):
                    workout.equipment.add(eq_map['Machine'])
                else:
                    workout.equipment.add(eq_map['Bodyweight'])

            # Ensure clear step-by-step instructions
            if not workout.steps.exists():
                mod_txt = MODALITY_LABELS.get(mod, 'controlled')
                jt_txt = JOINT_LABELS.get(jt, 'strength')
                WorkoutStep.objects.create(
                    workout=workout,
                    order=1,
                    description=f'Build strength with {title}, targeting {", ".join(muscles[:3])}.',
                )
                WorkoutStep.objects.create(
                    workout=workout,
                    order=2,
                    description=f'Set up with stable posture and engage your core before starting the {pp.lower()} movement.',
                )
                WorkoutStep.objects.create(
                    workout=workout,
                    order=3,
                    description=f'Perform the {jt_txt} {mod_txt} motion smoothly through a full range of motion.',
                )
                WorkoutStep.objects.create(
                    workout=workout,
                    order=4,
                    description=f'Return with control to the starting position and complete {sets_val} sets of {reps_val} reps.',
                )

        # 3b. Seed all video-backed exercises from assets/workout/ (via seed_demo.WORKOUT_DATA)
        from workout.management.commands.seed_demo import WORKOUT_DATA

        assets_dir = os.path.join(base_dir, 'assets')
        video_by_title = {}

        for group in WORKOUT_DATA:
            eq_title = group.get('equipment') or 'Bodyweight'
            eq_obj = eq_map.get(eq_title) or Equipment.objects.filter(title__iexact=eq_title).first()
            if not eq_obj:
                eq_obj = Equipment.objects.create(
                    title=eq_title,
                    description=f'{eq_title} resistance training equipment.',
                    image_url=pick_equipment_network_image(eq_title),
                )
            group_flag = group.get('flag', 'gym')
            for item in group.get('workouts', []):
                w_title = item['title'].strip()
                vid_rel = (item.get('video') or '').strip()
                vid_url = f'/assets/{vid_rel}' if (vid_rel and os.path.exists(os.path.join(assets_dir, vid_rel))) else ''
                if vid_url:
                    video_by_title[w_title.lower()] = vid_url

                muscles = list(item.get('muscles') or [])
                m_text = f'{w_title} {" ".join(muscles)}'.lower()
                if any(k in m_text for k in ('plank', 'crunch', 'oblique', 'twist', 'core', 'abs', 'mountain climber')):
                    cat_obj = cat_map['Core']
                elif any(k in m_text for k in ('squat', 'lunge', 'leg', 'glute', 'hip', 'quad', 'hamstring', 'band walk', 'burpee', 'jumping jack', 'cardio circuit')):
                    cat_obj = cat_map['Legs']
                elif any(k in m_text for k in ('shoulder', 'overhead press', 'front raise', 'delt')):
                    cat_obj = cat_map['Shoulders']
                elif any(k in m_text for k in ('bench press', 'chest', 'push up', 'push-up')):
                    cat_obj = cat_map['Chest']
                elif any(k in m_text for k in ('pulldown', 'pull up', 'pull-up', 'row', 'lat')):
                    cat_obj = cat_map['Back']
                elif any(k in m_text for k in ('curl', 'bicep', 'tricep', 'kickback', 'extension')):
                    cat_obj = cat_map['Arms']
                else:
                    cat_obj = cat_map['Legs']

                region = cat_obj.body_region
                img_url = pick_workout_network_image(
                    title=w_title,
                    muscle_group=' '.join(muscles),
                    body_region=region,
                )
                lvl_raw = (item.get('level') or 'beginner').strip().lower()
                lvl = lvl_raw if lvl_raw in ('beginner', 'intermediate', 'hard') else 'beginner'

                workout = Workout.objects.filter(title__iexact=w_title).first()
                if not workout:
                    workout = Workout.objects.create(
                        title=w_title,
                        image_url=img_url,
                        video_url=vid_url,
                        duration_minutes=int(item.get('duration') or 20),
                        level=lvl,
                        flag=group_flag,
                        sets=str(item.get('sets') or '3'),
                        reps=str(item.get('reps') or '10-12'),
                        rest=str(item.get('rest') or '60s'),
                        target_muscles=muscles,
                        category=cat_obj,
                        calories=120,
                        is_active=True,
                    )
                    created_workouts += 1
                else:
                    changed = False
                    if vid_url and not workout.video_url:
                        workout.video_url = vid_url
                        changed = True
                    if not workout.image_url:
                        workout.image_url = img_url
                        changed = True
                    if not workout.target_muscles and muscles:
                        workout.target_muscles = muscles
                        changed = True
                    if changed:
                        workout.save()
                        updated_workouts += 1

                if eq_obj and not workout.equipment.filter(pk=eq_obj.pk).exists():
                    workout.equipment.add(eq_obj)

                if not workout.steps.exists():
                    for idx, step_desc in enumerate(item.get('steps') or [], start=1):
                        WorkoutStep.objects.create(workout=workout, order=idx, description=step_desc)

        # Map local asset videos onto matching spreadsheet exercises too
        video_synonyms = {
            'barbell bench press': '/assets/workout/barbell/FeetFlatBenchPress.mp4',
            'chest press': '/assets/workout/machine/ChestPressMachine.mp4',
            'lat pulldown': '/assets/workout/machine/LatPulldownMachine.mp4',
            'close-grip lat pulldown': '/assets/workout/machine/LatPulldownMachine.mp4',
            'reverse-grip lat pulldown': '/assets/workout/machine/ReverseGripLatPulldown.mp4',
            'pull-up': '/assets/workout/machine/RearPullup.mp4',
            'assisted pull-up': '/assets/workout/machine/RearPullup.mp4',
            'leg extension': '/assets/workout/machine/LegExtensionMachine.mp4',
            'leg press': '/assets/workout/machine/InclineLegPress.mp4',
            'dumbbell bicep curl': '/assets/workout/dumble/DumbbellStandingBicepsCurl.mp4',
            'alternating dumbbell curl': '/assets/workout/dumble/DumbbellStandingBicepsCurl.mp4',
            'dumbbell shoulder press': '/assets/workout/dumble/DumbbellStandingOverheadPress.mp4',
            'dumbbell alternating shoulder press': '/assets/workout/dumble/DumbbellStandingOverheadPress.mp4',
            'dumbbell front raise': '/assets/workout/dumble/DumbbellStandingFrontRaiseAboveHead.mp4',
            'front plank (from knees)': '/assets/workout/body_weight/1100779579-preview.mp4',
            'front plank (from toes)': '/assets/workout/body_weight/1100779579-preview.mp4',
            'hip lift': '/assets/workout/body_weight/1110720947-preview.mp4',
            'elevated hip lift': '/assets/workout/body_weight/1110720947-preview.mp4',
            'barbell lunge': '/assets/workout/body_weight/WalkingLunges.mp4',
            'dumbbell lunge': '/assets/workout/body_weight/WalkingLunges.mp4',
            'barbell squat': '/assets/workout/body_weight/1098699589-preview.mp4',
            'dumbbell squat': '/assets/workout/body_weight/1098699589-preview.mp4',
            'bodyweight air squats': '/assets/workout/body_weight/1098699589-preview.mp4',
            'sumo squats': '/assets/workout/body_weight/KettlebellSumoSquat.mp4',
            'jump squats': '/assets/workout/cardio/JumpSquat.mp4',
            'mountain climber tempo': '/assets/workout/cardio/MountainClimber.mp4',
        }
        for title_k, v_path in {**video_synonyms, **video_by_title}.items():
            rel = v_path.removeprefix('/assets/')
            if os.path.exists(os.path.join(assets_dir, rel)):
                Workout.objects.filter(title__iexact=title_k, video_url='').update(video_url=v_path)

        # 3c. Seed exercises from resources/exercises-dataset-main/data/exercises.json
        dataset_dir = os.path.join(resources_dir, 'exercises-dataset-main')
        dataset_json_path = os.path.join(dataset_dir, 'data', 'exercises.json')
        dataset_titles = set()
        from workout import unified_dataset as _ud
        if _ud.UNIFIED_JSON.exists():
            # Single global dataset: load it instead of the legacy exercises.json.
            from django.core.management import call_command
            call_command('load_unified_dataset', stdout=self.stdout)
            dataset_titles = {r['name'].strip().lower() for r in _ud.load_unified()}
        elif os.path.exists(dataset_json_path):
            import json

            with open(dataset_json_path, encoding='utf-8') as fp:
                ds_items = json.load(fp)

            body_part_to_cat = {
                'chest': cat_map['Chest'],
                'shoulders': cat_map['Shoulders'],
                'neck': cat_map['Shoulders'],
                'back': cat_map['Back'],
                'upper arms': cat_map['Arms'],
                'lower arms': cat_map['Arms'],
                'upper legs': cat_map['Legs'],
                'lower legs': cat_map['Legs'],
                'waist': cat_map['Core'],
            }
            home_eq_keys = {
                'body weight', 'dumbbell', 'band', 'resistance band',
                'kettlebell', 'stability ball', 'wheel roller', 'bosu ball',
                'medicine ball', 'roller', 'rope',
            }
            eq_alias = {
                'body weight': 'Bodyweight',
                'barbell': 'Barbell',
                'ez barbell': 'Barbell',
                'olympic barbell': 'Barbell',
                'trap bar': 'Barbell',
                'dumbbell': 'Dumbbell',
                'cable': 'Cable',
                'leverage machine': 'Machine',
                'smith machine': 'Machine',
                'sled machine': 'Machine',
                'elliptical machine': 'Machine',
                'stationary bike': 'Machine',
                'stepmill machine': 'Machine',
                'skierg machine': 'Machine',
                'upper body ergometer': 'Machine',
                'assisted': 'Machine',
                'hammer': 'Machine',
            }

            existing_by_title = {
                w.title.strip().lower(): w
                for w in Workout.objects.select_related('category').prefetch_related('steps').all()
            }
            steps_to_create = []

            for item in ds_items:
                raw_name = (item.get('name') or '').strip()
                if not raw_name:
                    continue
                t_key = raw_name.lower()
                dataset_titles.add(t_key)

                bp = (item.get('body_part') or item.get('category') or '').strip().lower()
                target_raw = (item.get('target') or '').strip()
                sec_raw = [str(m).strip() for m in (item.get('secondary_muscles') or []) if str(m).strip()]

                cat_obj = body_part_to_cat.get(bp)
                if not cat_obj:
                    # Cardio or unmapped: classify by target/name
                    hint = f'{t_key} {target_raw} {" ".join(sec_raw)}'.lower()
                    if any(k in hint for k in ('abs', 'core', 'oblique', 'waist', 'plank')):
                        cat_obj = cat_map['Core']
                    elif any(k in hint for k in ('shoulder', 'chest', 'back', 'arm', 'bicep', 'tricep')):
                        cat_obj = cat_map['Shoulders']
                    else:
                        cat_obj = cat_map['Legs']

                muscles = []
                for m in [target_raw] + sec_raw:
                    if m:
                        m_title = m.title()
                        if m_title not in muscles:
                            muscles.append(m_title)
                if not muscles:
                    muscles = [cat_obj.name]

                eq_raw = (item.get('equipment') or 'body weight').strip().lower()
                eq_canon = eq_alias.get(eq_raw, eq_raw.title())
                eq_obj = eq_map.get(eq_canon)
                if not eq_obj:
                    eq_obj = Equipment.objects.filter(title__iexact=eq_canon).first()
                    if not eq_obj:
                        eq_obj = Equipment.objects.create(
                            title=eq_canon,
                            description=f'{eq_canon} training equipment.',
                            image_url=pick_equipment_network_image(eq_canon),
                        )
                    eq_map[eq_canon] = eq_obj

                img_rel = (item.get('image') or '').strip().lstrip('/')
                vid_rel = (item.get('gif_url') or '').strip().lstrip('/')
                img_url = (
                    f'/dataset-media/{img_rel}'
                    if (img_rel and os.path.exists(os.path.join(dataset_dir, img_rel)))
                    else pick_workout_network_image(
                        title=raw_name,
                        muscle_group=' '.join(muscles),
                        body_region=cat_obj.body_region,
                    )
                )
                vid_url = (
                    f'/dataset-media/{vid_rel}'
                    if (vid_rel and os.path.exists(os.path.join(dataset_dir, vid_rel)))
                    else ''
                )

                is_plank = 'plank' in t_key or 'hold' in t_key
                sets_val = '3' if is_plank else '3-4'
                reps_val = '30s-60s' if is_plank else '10-12'
                rest_val = '45s' if is_plank else '60s'
                flag_val = 'home' if eq_raw in home_eq_keys else 'gym'
                lvl_val = 'beginner' if eq_raw in {'body weight', 'band', 'resistance band', 'assisted'} else 'intermediate'

                inst_steps = ((item.get('instruction_steps') or {}).get('en') or [])
                if not inst_steps:
                    inst_en = ((item.get('instructions') or {}).get('en') or '').strip()
                    if inst_en:
                        inst_steps = [s.strip() for s in inst_en.split('.') if s.strip()][:5]

                w = existing_by_title.get(t_key)
                if w:
                    changed = False
                    if vid_url and not w.video_url:
                        w.video_url = vid_url
                        changed = True
                    if img_url and (not w.image_url or 'unsplash.com' in w.image_url):
                        w.image_url = img_url
                        changed = True
                    if not w.target_muscles and muscles:
                        w.target_muscles = muscles
                        changed = True
                    if changed:
                        w.save()
                        updated_workouts += 1
                    if eq_obj and not w.equipment.filter(pk=eq_obj.pk).exists():
                        w.equipment.add(eq_obj)
                    if inst_steps and w.steps.count() == 0:
                        for idx, desc in enumerate(inst_steps, start=1):
                            steps_to_create.append(WorkoutStep(workout=w, order=idx, description=desc))
                else:
                    w = Workout.objects.create(
                        title=raw_name.title(),
                        image_url=img_url,
                        video_url=vid_url,
                        duration_minutes=15,
                        level=lvl_val,
                        flag=flag_val,
                        sets=sets_val,
                        reps=reps_val,
                        rest=rest_val,
                        target_muscles=muscles,
                        category=cat_obj,
                        calories=120,
                        is_active=True,
                    )
                    w.equipment.add(eq_obj)
                    existing_by_title[t_key] = w
                    created_workouts += 1
                    for idx, desc in enumerate(inst_steps, start=1):
                        steps_to_create.append(WorkoutStep(workout=w, order=idx, description=desc))

            if steps_to_create:
                WorkoutStep.objects.bulk_create(steps_to_create, batch_size=1000)

        # 4. Audit & fix body_region, category, target_muscles, and image_url for ALL existing workouts in DB
        core_keywords = (
            'plank', 'crunch', 'sit-up', 'sit up', 'abdominal', 'oblique',
            'heel touch', 'superman', 'back raise', 'core', 'mountain climber',
            'cat-cow', 'cobra pose',
        )
        lower_keywords = (
            'squat', 'lunge', 'leg press', 'leg extension', 'leg curl',
            'calf', 'calves', 'glute', 'hip thrust', 'hip lift', 'hip opener',
            'hamstring', 'quad', 'deadlift', 'warrior ii', 'pigeon pose',
            'forward fold', 'forward bend', 'greatest stretch',
            'band walk', 'burpee', 'jumping jack', 'cardio circuit',
        )
        shoulders_keywords = ('shoulder', 'delt', 'arnold', 'front raise', 'external rotation', 'arm circles', 'downward-facing dog')
        chest_keywords = ('chest', 'bench press', 'push-up', 'push up', 'pectoralis', 'bodyweight burn')
        back_keywords = ('pull-up', 'pull up', 'pulldown', 'row', 'lat ', 'rhomboid', 'yoga', 'mobility', "child's pose", 'savasana')
        arms_keywords = ('curl', 'tricep', 'bicep', 'dip', 'arm', 'kickback')

        legacy_target_muscles = {
            '5 min bodyweight burn': ['Chest', 'Core', 'Full Body'],
            '20-min yoga restoreative class': ['Back', 'Shoulders', 'Hips'],
            '5 sets squats': ['Quads', 'Glutes', 'Hamstrings'],
            '5 min morning mobility': ['Back', 'Shoulders', 'Hips'],
            'squat jump': ['Quads', 'Glutes', 'Calves'],
            'push-up': ['Chest', 'Pectoralis', 'Triceps'],
            'mountain climber tempo': ['Core', 'Abdominals', 'Hip Flexors'],
            'mountain climber': ['Core', 'Abdominals', 'Hip Flexors'],
            'glute bridge': ['Glutes', 'Hamstrings'],
            'plank hold': ['Core', 'Abdominals'],
            "child's pose": ['Back', 'Shoulders', 'Hips'],
            'cat-cow stretch': ['Core', 'Lower Back', 'Spine'],
            'downward-facing dog': ['Shoulders', 'Back', 'Hamstrings'],
            'warrior ii': ['Quads', 'Glutes', 'Hips'],
            'cobra pose': ['Core', 'Abdominals', 'Lower Back'],
            'pigeon pose': ['Hips', 'Glutes'],
            'seated forward fold': ['Hamstrings', 'Lower Back'],
            'savasana': ['Back', 'Full Body'],
            'bodyweight air squats': ['Quads', 'Glutes', 'Hamstrings'],
            'sumo squats': ['Quads', 'Adductors', 'Glutes'],
            'squat pulse': ['Quads', 'Glutes'],
            'isometric squat hold': ['Quads', 'Glutes'],
            'jump squats': ['Quads', 'Glutes', 'Calves'],
            'arm circles & overhead reach': ['Shoulders', 'Arms'],
            'dynamic hip openers': ['Hips', 'Glutes', 'Adductors'],
            'standing forward bend to reach': ['Hamstrings', 'Calves', 'Lower Back'],
            "world's greatest stretch": ['Hips', 'Hamstrings', 'Thoracic Spine'],
        }

        anatomical_names = {'Shoulders', 'Chest', 'Back', 'Arms', 'Legs', 'Core'}
        synthetic_plan_titles = {
            '5 min bodyweight burn: your second strenght class',
            '20-min yoga restoreative class',
            '5 sets squats for increase leg strength.',
            '5 min morning mobility for lose body.',
        }

        for w in Workout.objects.select_related('category').all():
            t_low = w.title.lower()
            if t_low in synthetic_plan_titles:
                if w.is_active:
                    w.is_active = False
                    w.save(update_fields=['is_active'])
                continue

            if not w.target_muscles:
                for key, muscles in legacy_target_muscles.items():
                    if key in t_low:
                        w.target_muscles = muscles
                        break

            m_low = ' '.join(w.target_muscles or []).lower()
            combined_text = f'{t_low} {m_low}'

            if 'downward-facing dog' in t_low:
                w.category = cat_map['Shoulders']
            elif t_low not in combined and t_low not in dataset_titles:
                if any(k in combined_text for k in core_keywords):
                    if not w.category or w.category.body_region != 'core':
                        w.category = cat_map['Core']
                elif any(k in combined_text for k in lower_keywords):
                    if not w.category or w.category.body_region != 'lower_body':
                        w.category = cat_map['Legs']
                elif not w.category or w.category.name not in anatomical_names:
                    if any(k in combined_text for k in shoulders_keywords):
                        w.category = cat_map['Shoulders']
                    elif any(k in combined_text for k in chest_keywords):
                        w.category = cat_map['Chest']
                    elif any(k in combined_text for k in back_keywords):
                        w.category = cat_map['Back']
                    elif any(k in combined_text for k in arms_keywords):
                        w.category = cat_map['Arms']
                    else:
                        w.category = cat_map['Back']

            region = w.category.body_region if w.category else 'upper_body'
            if not w.image_url:
                w.image_url = pick_workout_network_image(
                    title=w.title,
                    muscle_group=' '.join(w.target_muscles or []),
                    body_region=region,
                )
            w.save()

            # Ensure active legacy exercises also have clear multi-step instructions
            if w.is_active and w.steps.count() == 1:
                muscles_txt = ', '.join((w.target_muscles or ['target muscles'])[:3])
                WorkoutStep.objects.create(
                    workout=w,
                    order=2,
                    description=f'Maintain controlled form and engage {muscles_txt} throughout each repetition.',
                )
                WorkoutStep.objects.create(
                    workout=w,
                    order=3,
                    description=f'Complete {w.sets or "3"} sets of {w.reps or "10-12"} reps with {w.rest or "60s"} rest between sets.',
                )

        # 5. Backfill network image_url on ALL WorkoutPlans, ensure New-to-Fitness plans are beginner,
        # and link PlanExercises to canonical Workouts
        for plan in WorkoutPlan.objects.all():
            updated_fields = []
            if not plan.image_url:
                plan.image_url = pick_plan_network_image(plan.title, plan.location)
                updated_fields.append('image_url')
            if (
                'resistance training - full body' in plan.title.lower()
                or 'home / minimal equipment - full body' in plan.title.lower()
            ) and plan.level != 'beginner':
                plan.level = 'beginner'
                updated_fields.append('level')
            if updated_fields:
                plan.save(update_fields=updated_fields)

        linked_pe = 0
        for pe in WorkoutPlanExercise.objects.filter(workout__isnull=True):
            w = Workout.objects.filter(title__iexact=pe.title.strip()).first()
            if w:
                pe.workout = w
                pe.save(update_fields=['workout'])
                linked_pe += 1

        if _ud.UNIFIED_JSON.exists():
            # Rebuild the free New to Fitness plans from bespoke_workout_plans.xlsx, linked to the unified catalog
            from django.core.management import call_command as _call
            _call('load_new_to_fitness_plans', stdout=self.stdout)

        # Summary stats
        upper_cnt = Workout.objects.filter(is_active=True, category__body_region='upper_body').count()
        lower_cnt = Workout.objects.filter(is_active=True, category__body_region='lower_body').count()
        core_cnt = Workout.objects.filter(is_active=True, category__body_region='core').count()
        missing_imgs = Workout.objects.filter(is_active=True, image_url='').count()

        self.stdout.write(
            self.style.SUCCESS(
                f'Catalog seeded & verified! Created={created_workouts}, Updated={updated_workouts}, '
                f'LinkedPlanExercises={linked_pe}. '
                f'Active workouts by region: Upper={upper_cnt}, Lower={lower_cnt}, Core={core_cnt}. '
                f'Missing workout image_url={missing_imgs}.'
            )
        )
