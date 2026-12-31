"""
Domain services for workout access control, AI scan quota & plan generation,
and progress activity breakdown.
"""

import json
import logging
import requests as ai_requests
from django.conf import settings as django_settings
from rest_framework import status
from rest_framework.response import Response

from dashboard.models import ScanLog
from .models import Workout, WorkoutLog, WorkoutPlan, WorkoutPlanExercise, WorkoutSession, WorkoutSessionSet, WorkoutSet

logger = logging.getLogger(__name__)

FREE_SCAN_LIMIT = 2


def is_user_pro(user) -> bool:
    """Return True if the user is authenticated and has an active HYKX Pro subscription."""
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    return bool(getattr(user, 'is_premium', False))


def pick_free_plan(location: str):
    """The free "New to Fitness" programme for a location ('gym' or 'home')."""
    qs = WorkoutPlan.objects.filter(
        is_active=True, location__iexact=location
    ).prefetch_related('exercises__workout__steps', 'plan_days__exercises__workout__steps', 'category')
    # Explicit key: the free New to Fitness programme for this location.
    explicit = qs.filter(program='new_to_fitness').order_by('id').first()
    if explicit:
        return explicit
    logger.warning(
        "No WorkoutPlan with program='new_to_fitness' for location=%s; falling back to title lookup. "
        "Run: python manage.py load_new_to_fitness_plans", location)
    if location.lower() == 'gym':
        preferred = (
            qs.filter(title__iexact='Gym Workout Plan').first()
            or qs.filter(title__icontains='Resistance Training - Full Body').first()
        )
    else:
        preferred = (
            qs.filter(title__iexact='Home Workout Plan').first()
            or qs.filter(title__icontains='Home / Minimal Equipment - Full Body').first()
        )
    return (
        preferred
        or qs.filter(level='beginner', title__icontains='Full Body').first()
        or qs.filter(level='beginner').first()
        or qs.filter(title__icontains='Full Body').first()
        or qs.first()
    )


def _free_plan_ids() -> set:
    return {plan.pk for plan in (pick_free_plan('gym'), pick_free_plan('home')) if plan}


def _free_workout_ids(user, plan_ids: set) -> set:
    """Workouts a free user may log: the free plans plus their free equipment scans."""
    ids = set(
        WorkoutPlanExercise.objects.filter(plan_id__in=plan_ids, workout__isnull=False)
        .values_list('workout_id', flat=True)
    )
    scanned = list(
        ScanLog.objects.filter(user=user, equipment__isnull=False)
        .order_by('pk').values_list('equipment_id', flat=True)[:FREE_SCAN_LIMIT]
    )
    ids.update(Workout.objects.filter(equipment__in=scanned).values_list('pk', flat=True))
    return ids


def check_workout_access(request, workout_ids=(), plan_id=None, source=None):
    """
    Guard for logging or finishing a workout. Viewing workout details is free for everyone.

      - HYKX Pro subscribers: everything.
      - Free users: the New to Fitness plans, and workouts for their free equipment scans.
        Anything opened from Browse Workouts needs HYKX Pro.

    What is free is decided from server data, never from client-supplied ids of
    plans or scans. Pass plan_id for a whole-plan action and workout_ids for the
    individual workouts being logged.

    Returns None if allowed, or a DRF 403 Response with `code='premium_required'`.
    """
    if is_user_pro(request.user):
        return None

    if (source or '').strip().lower() != 'browse':
        try:
            ids = {int(i) for i in workout_ids if i not in (None, '')}
            plan = int(plan_id) if plan_id else None
        except (ValueError, TypeError):
            ids, plan = set(), None
        free_plans = _free_plan_ids()
        if (ids or plan) and (plan is None or plan in free_plans):
            if ids <= _free_workout_ids(request.user, free_plans):
                return None

    return Response(
        {
            'detail': 'Subscribe to HYKX Pro to log and finish this workout.',
            'code': 'premium_required',
        },
        status=status.HTTP_403_FORBIDDEN,
    )


def get_scan_quota(user) -> dict:
    """
    Compute the user's equipment scan quota.
    Free users get FREE_SCAN_LIMIT (2) successful scans; HYKX Pro users get unlimited scans.
    """
    pro = is_user_pro(user)
    if not user or not getattr(user, 'is_authenticated', False):
        return {
            'is_pro': False,
            'free_limit': FREE_SCAN_LIMIT,
            'used': 0,
            'remaining': FREE_SCAN_LIMIT,
            'can_scan': True,
        }

    used = ScanLog.objects.filter(user=user, equipment__isnull=False).count()
    if pro:
        return {
            'is_pro': True,
            'free_limit': FREE_SCAN_LIMIT,
            'used': used,
            'remaining': None,
            'can_scan': True,
        }

    remaining = max(0, FREE_SCAN_LIMIT - used)
    return {
        'is_pro': False,
        'free_limit': FREE_SCAN_LIMIT,
        'used': used,
        'remaining': remaining,
        'can_scan': remaining > 0,
    }


def _resolve_media_url(field, request=None, obj=None):
    if field:
        url = getattr(field, 'url', None) or str(field)
        if url and (url.startswith('http') or url.startswith('/')):
            if request and url.startswith('/'):
                return request.build_absolute_uri(url)
            return url
    if obj is not None:
        direct = (getattr(obj, 'image_url', None) or '').strip()
        if direct:
            if request and direct.startswith('/'):
                return request.build_absolute_uri(direct)
            return direct
        from .image_catalog import pick_workout_network_image
        cat = getattr(obj, 'category', None)
        return pick_workout_network_image(
            title=getattr(obj, 'title', '') or '',
            muscle_group=' '.join(getattr(obj, 'target_muscles', None) or []),
            body_region=getattr(cat, 'body_region', '') if cat else '',
        )
    return None


def _parse_sets_int(value, default: int = 3) -> int:
    """Safely parse sets strings like '3-4' or '4' into an integer."""
    if value is None:
        return default
    if isinstance(value, int):
        return max(1, value)
    text = str(value).strip()
    digits = ''
    for ch in text:
        if ch.isdigit():
            digits += ch
        elif digits:
            break
    return max(1, int(digits)) if digits else default


def _build_rule_based_plan(equipment, workouts, request=None) -> dict:
    """Deterministic fallback workout plan when AI generation is unavailable."""
    workout_list = list(workouts[:4])
    exercises_payload = []
    total_sets = 0

    for w in workout_list:
        sets_count = _parse_sets_int(w.sets, default=3)
        total_sets += sets_count
        exercises_payload.append({
            'workout_id': w.id,
            'title': w.title,
            'sets': sets_count,
            'reps': str(w.reps or '8-12'),
            'rest': str(w.rest or '60s'),
            'notes': w.description[:140] if w.description else f'Focus on controlled form using {equipment.title}.',
            'target_muscles': list(w.target_muscles or []),
            'image': _resolve_media_url(w.image, request, obj=w),
        })

    estimated_minutes = max(15, len(exercises_payload) * 10)
    return {
        'title': f'{equipment.title} AI Workout Plan',
        'summary': (
            f'Structured {len(exercises_payload)}-exercise session tailored for '
            f'{equipment.title} to build strength and proper technique.'
        ),
        'generated_by': 'rules',
        'estimated_minutes': estimated_minutes,
        'total_sets': total_sets,
        'warm_up': '5 minutes of light cardio and dynamic joint mobility for the target muscles.',
        'cool_down': '5 minutes of static stretching and controlled breathing.',
        'exercises': exercises_payload,
    }


def build_ai_workout_plan(equipment, workouts, request=None) -> dict | None:
    """
    Generate an AI workout plan for the identified equipment using the configured
    OpenAI or Gemini key, with a deterministic rule-based fallback.
    """
    if not equipment:
        return None

    workout_list = list(workouts[:6])
    if not workout_list:
        workout_list = list(Workout.objects.filter(is_active=True)[:4])

    base_plan = _build_rule_based_plan(equipment, workout_list, request=request)

    api_key = (
        getattr(django_settings, 'API_KEY', None)
        or getattr(django_settings, 'OPENAI_API_KEY', None)
        or getattr(django_settings, 'GEMINI_API_KEY', None)
    )
    if not api_key or not workout_list:
        return base_plan

    exercise_catalog = [
        {'id': w.id, 'title': w.title, 'muscles': w.target_muscles or []}
        for w in workout_list
    ]
    prompt = (
        f"Create a concise workout plan for gym equipment '{equipment.title}'. "
        f"Pick up to 4 exercises from this catalog: {json.dumps(exercise_catalog)}. "
        'Respond ONLY with valid JSON: '
        '{"title": str, "summary": str, "estimated_minutes": int, "warm_up": str, "cool_down": str, '
        '"exercises": [{"workout_id": int, "sets": int, "reps": str, "rest": str, "notes": str}]}'
    )

    try:
        parsed = None
        if api_key.startswith('sk-'):
            resp = ai_requests.post(
                'https://api.openai.com/v1/chat/completions',
                headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
                json={
                    'model': 'gpt-4o-mini',
                    'messages': [{'role': 'user', 'content': prompt}],
                    'response_format': {'type': 'json_object'},
                    'max_tokens': 450,
                    'temperature': 0.3,
                },
                timeout=12,
            )
            if resp.status_code == 200:
                parsed = json.loads(resp.json()['choices'][0]['message']['content'])
        else:
            model_name = getattr(django_settings, 'GEMINI_MODEL', 'gemini-1.5-flash')
            url = f'https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}'
            resp = ai_requests.post(
                url,
                json={
                    'contents': [{'parts': [{'text': prompt}]}],
                    'generationConfig': {'response_mime_type': 'application/json', 'temperature': 0.3},
                },
                timeout=12,
            )
            if resp.status_code == 200:
                raw = resp.json()['candidates'][0]['content']['parts'][0]['text']
                parsed = json.loads(raw)

        if not isinstance(parsed, dict) or not isinstance(parsed.get('exercises'), list):
            return base_plan

        by_id = {w.id: w for w in workout_list}
        ai_exercises = []
        total_sets = 0
        for item in parsed['exercises']:
            if not isinstance(item, dict):
                continue
            wid = item.get('workout_id')
            w = by_id.get(wid)
            if not w:
                continue
            sets_count = _parse_sets_int(item.get('sets'), default=_parse_sets_int(w.sets, default=3))
            total_sets += sets_count
            ai_exercises.append({
                'workout_id': w.id,
                'title': w.title,
                'sets': sets_count,
                'reps': str(item.get('reps') or w.reps or '8-12'),
                'rest': str(item.get('rest') or w.rest or '60s'),
                'notes': str(item.get('notes') or ''),
                'target_muscles': list(w.target_muscles or []),
                'image': _resolve_media_url(w.image, request, obj=w),
            })

        if not ai_exercises:
            return base_plan

        return {
            'title': str(parsed.get('title') or base_plan['title']),
            'summary': str(parsed.get('summary') or base_plan['summary']),
            'generated_by': 'ai',
            'estimated_minutes': int(parsed.get('estimated_minutes') or base_plan['estimated_minutes']),
            'total_sets': total_sets,
            'warm_up': str(parsed.get('warm_up') or base_plan['warm_up']),
            'cool_down': str(parsed.get('cool_down') or base_plan['cool_down']),
            'exercises': ai_exercises,
        }
    except Exception as exc:
        logger.warning('AI workout plan generation fallback triggered: %s', exc)
        return base_plan


def _format_volume_display(volume: float) -> str:
    vol = round(float(volume or 0), 1)
    if vol.is_integer():
        return f'{int(vol):,} kg'
    return f'{vol:,.1f} kg'


def session_minutes(session) -> int:
    """Active minutes of a finished session, at least one (same as the calories it was given)."""
    return max(1, (session.duration_seconds or 0) // 60)


def standalone_logs(sessions, logs) -> list:
    """Logs that are not the history copy written when a session is finished."""
    mirrors = {(f'Completed {s.title}', s.completed_at.date()) for s in sessions if s.completed_at}
    return [log for log in logs if (log.note, log.logged_at.date()) not in mirrors]


def daily_activity(user, day) -> dict:
    """The Daily Activity numbers, counted the same way as the progress summary."""
    sessions = list(WorkoutSession.objects.filter(user=user, status='completed', completed_at__date=day))
    logs = standalone_logs(sessions, WorkoutLog.objects.filter(user=user, logged_at__date=day))
    return {
        'date': day.isoformat(),
        'calories': sum(s.calories_burned or 0 for s in sessions) + sum(l.calories_burned or 0 for l in logs),
        'active_minutes': sum(map(session_minutes, sessions)) + sum(l.duration_minutes or 0 for l in logs),
        'workouts': len(sessions) + len(logs),
    }


def build_progress_activities(sessions, logs, request=None) -> list:
    """
    Build the `activities` list expected by DailyActivityScreen and ProgressView,
    containing per-exercise sets, reps, weights (kg), muscle groups, images, and completion times.
    """
    activities = []

    for s in sessions:
        exercises_data = []
        session_muscles = set(s.muscle_groups or [])
        activity_image = None
        activity_body_region = ''

        for se in s.session_exercises.all():
            ex_obj = se.exercise
            muscles = list(ex_obj.target_muscles or []) if ex_obj else []
            for m in muscles:
                session_muscles.add(m)

            ex_img = _resolve_media_url(ex_obj.image, request, obj=ex_obj) if ex_obj else None
            if not activity_image and ex_img:
                activity_image = ex_img
            if not activity_body_region and ex_obj and ex_obj.category:
                activity_body_region = ex_obj.category.body_region or ''

            sets_qs = se.sets.filter(is_completed=True)
            if not sets_qs.exists():
                sets_qs = se.sets.all()

            sets_data = [
                {
                    'set_number': st.set_number,
                    'reps': st.reps or 0,
                    'weight_kg': float(st.weight_kg or 0),
                }
                for st in sets_qs
            ]

            completed_ts = se.completed_at or s.completed_at
            exercises_data.append({
                'workout_id': ex_obj.id if ex_obj else None,
                'title': se.display_title,
                'image': ex_img,
                'muscles': muscles,
                'completed_at': completed_ts.isoformat() if completed_ts else None,
                'sets': sets_data,
            })

        if not activity_image and s.workout:
            activity_image = _resolve_media_url(s.workout.image, request, obj=s.workout)
        if not activity_body_region and s.workout and s.workout.category:
            activity_body_region = s.workout.category.body_region or ''

        vol = float(s.total_volume or 0)
        if not vol:
            vol = sum(
                (st['weight_kg'] * st['reps'])
                for ex in exercises_data
                for st in ex['sets']
            )

        total_sets = s.total_sets or sum(len(ex['sets']) for ex in exercises_data)
        total_reps = sum(st['reps'] for ex in exercises_data for st in ex['sets'])
        activities.append({
            'type': 'session',
            'id': s.id,
            'title': s.title or 'Workout Session',
            'image': activity_image,
            'body_region': activity_body_region,
            'completed_at': s.completed_at.isoformat() if s.completed_at else None,
            'duration_minutes': session_minutes(s),
            'calories_burned': s.calories_burned or 0,
            'total_sets': total_sets,
            'total_reps': total_reps,
            'total_volume_kg': round(vol, 2),
            'total_volume_display': _format_volume_display(vol),
            'muscle_groups': sorted(session_muscles),
            'exercises': exercises_data,
        })

    # Logs made without a session (session history copies are skipped)
    for log in standalone_logs(sessions, logs):
        w = log.workout
        muscles = list(w.target_muscles or []) if w else []
        w_img = _resolve_media_url(w.image, request, obj=w) if w else None
        w_region = (w.category.body_region or '') if (w and w.category) else ''
        sets_data = [
            {
                'set_number': idx + 1,
                'reps': st.reps or 0,
                'weight_kg': float(st.kg or 0),
            }
            for idx, st in enumerate(log.sets.all())
        ]
        vol = sum(st['weight_kg'] * st['reps'] for st in sets_data)
        total_reps = sum(st['reps'] for st in sets_data)
        activities.append({
            'type': 'log',
            'id': log.id,
            'title': w.title if w else 'Workout Log',
            'image': w_img,
            'body_region': w_region,
            'completed_at': log.logged_at.isoformat() if log.logged_at else None,
            'duration_minutes': log.duration_minutes or 0,
            'calories_burned': log.calories_burned or 0,
            'total_sets': len(sets_data),
            'total_reps': total_reps,
            'total_volume_kg': round(vol, 2),
            'total_volume_display': _format_volume_display(vol),
            'muscle_groups': sorted(set(muscles)),
            'exercises': [
                {
                    'workout_id': w.id,
                    'title': w.title,
                    'image': w_img,
                    'muscles': muscles,
                    'completed_at': log.logged_at.isoformat() if log.logged_at else None,
                    'sets': sets_data,
                }
            ] if w else [],
        })

    activities.sort(key=lambda item: item.get('completed_at') or '', reverse=True)
    return activities
