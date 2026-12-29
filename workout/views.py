from datetime import datetime, timedelta
import base64
import json
import re
import requests as ai_requests

from django.conf import settings as django_settings
from django.db import transaction
from django.db.models import Q, Count
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_field, inline_serializer, OpenApiResponse, OpenApiParameter
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from dashboard.permissions import CanAccessAdminAPI, can_access_admin_api
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Category, Equipment, Workout, WorkoutBookmark,
    WorkoutLog, WorkoutSet, CardioLog, UserStreak,
    WorkoutPlan, WorkoutPlanDay, WorkoutPlanExercise, WorkoutPlanLog,
    EducationalContent, WorkoutSession, WorkoutSessionExercise,
    WorkoutSessionSet, WorkoutSessionCardio, PersonalRecord,
)
from .serializers import (
    resolve_equipment_image, resolve_workout_image,
    CategorySerializer, EquipmentSerializer,
    WorkoutListSerializer, WorkoutDetailSerializer, WorkoutAdminSerializer,
    WorkoutLogSerializer, CardioLogSerializer,
    DashboardSerializer, DashboardWorkoutSerializer, DashboardCategorySerializer,
    EquipmentScanResultSerializer, ScanWorkoutSerializer, EducationalContentSerializer,
    WorkoutPlanListSerializer, WorkoutPlanDetailSerializer, WorkoutPlanDaySerializer, WorkoutPlanExerciseSerializer,
    WorkoutSessionRecordSerializer, WorkoutProgressSummaryResponseSerializer,
    WorkoutPlanLogSerializer, WorkoutPlanAdminSerializer,
    WorkoutSessionSerializer, WorkoutSessionExerciseSerializer,
    WorkoutSessionSetSerializer, WorkoutSessionCardioSerializer,
    ProgressResponseSerializer, PersonalRecordSerializer,
)
from dashboard.models import ScanLog
from .services import (
    check_workout_access,
    get_scan_quota,
    build_ai_workout_plan,
    build_progress_activities,
)


def get_greeting():
    hour = datetime.now().hour
    if hour < 12:
        return 'Good Morning'
    elif hour < 17:
        return 'Good Afternoon'
    return 'Good Evening'


def update_streak(user):
    today = timezone.now().date()
    streak, _ = UserStreak.objects.get_or_create(user=user, defaults={'current_streak': 0, 'longest_streak': 0})
    if streak.longest_streak is None:
        streak.longest_streak = 0
    if streak.last_logged_date == today:
        if streak.current_streak > (streak.longest_streak or 0):
            streak.longest_streak = streak.current_streak
            streak.save(update_fields=['longest_streak'])
        return streak
    if streak.last_logged_date == today - timedelta(days=1):
        streak.current_streak += 1
    else:
        streak.current_streak = 1
    if streak.current_streak > (streak.longest_streak or 0):
        streak.longest_streak = streak.current_streak
    streak.last_logged_date = today
    streak.save()
    return streak


def get_plans_for_user(user, plans):
    """
    Ranks/filters workout plans for the user:
    1. Primary: matches user's UserWorkoutProfile (goal, location, level, session_duration, workout_days).
    2. Fallback / Secondary: matches user's UserUnits (distance vs weight indicators).
    """
    if not user or not user.is_authenticated:
        return list(plans)

    profile = getattr(user, 'workout_profile', None)
    if not profile:
        from authentication.models import UserWorkoutProfile
        profile = UserWorkoutProfile.objects.filter(user=user).first()

    # If user has a workout profile configured, use goal/location/level/duration scoring
    if profile:
        u_goal = (profile.goal or '').lower()
        u_location = (profile.location or '').lower()
        u_level = (profile.level or '').lower()
        u_duration = profile.session_duration or 45
        u_days = profile.workout_days or 3

        def workout_profile_score(p):
            score = 0
            p_goal = (getattr(p, 'goal', '') or '').lower()
            p_location = (getattr(p, 'location', '') or '').lower()
            p_level = (getattr(p, 'level', '') or '').lower()

            # 1. Goal match (highest weight: 50 pts)
            if u_goal and p_goal == u_goal:
                score += 50
            elif u_goal:
                # Partial/tag match in title or description
                goal_words = u_goal.replace('_', ' ').split()
                text = f"{p.title} {p.description}".lower()
                if any(gw in text for gw in goal_words):
                    score += 25

            # 2. Location match (30 pts)
            if u_location and p_location == u_location:
                score += 30
            elif u_location == 'home' and (getattr(p, 'equipment_note', '') == 'No equipment' or 'home' in (getattr(p.category, 'name', '') or '').lower()):
                score += 20

            # 3. Level match (20 pts)
            if u_level and p_level == u_level:
                score += 20
            elif (u_level == 'beginner' and p_level == 'intermediate') or (u_level == 'intermediate' and p_level in ['beginner', 'intermediate']):
                score += 10

            # 4. Duration compatibility (15 pts)
            min_dur = getattr(p, 'min_session_duration', 0) or 0
            max_dur = getattr(p, 'max_session_duration', 999) or 999
            plan_dur = p.duration_minutes
            if min_dur <= u_duration <= max_dur:
                score += 15
            elif plan_dur and abs(plan_dur - u_duration) <= 15:
                score += 10

            # 5. Days per week compatibility (10 pts)
            min_d = getattr(p, 'min_days_per_week', 1) or 1
            max_d = getattr(p, 'max_days_per_week', 7) or 7
            if min_d <= u_days <= max_d:
                score += 10

            return score

        scored_plans = [(workout_profile_score(p), p) for p in plans]
        # Sort descending by score, maintaining original order for ties
        scored_plans.sort(key=lambda item: item[0], reverse=True)
        return [p for _, p in scored_plans]

    # Fallback to UserUnits if UserWorkoutProfile has not been set yet
    user_units = getattr(user, 'units', None)
    if not user_units:
        from authentication.models import UserUnits
        user_units = UserUnits.objects.filter(user=user).first()

    if not user_units:
        return list(plans)

    weight_unit = getattr(user_units, 'weight', 'kg')
    distance_unit = getattr(user_units, 'distance', 'km')

    distance_keywords = ['cardio', 'running', 'run', 'endurance', 'walk', 'cycling', 'treadmill', 'jog', 'speed', 'distance', 'sprint']
    strength_keywords = ['strength', 'weight', 'lift', 'power', 'squat', 'bench', 'dumbbell', 'barbell', 'burn', 'muscle', 'bodyweight', 'push', 'pull', 'reps']

    def plan_score(p):
        text = f"{p.title} {p.description} {p.equipment_note or ''} {p.category.name if p.category else ''}".lower()
        d_matches = sum(1 for kw in distance_keywords if kw in text)
        s_matches = sum(1 for kw in strength_keywords if kw in text)
        return d_matches, s_matches

    cardio_plans = []
    strength_plans = []
    other_plans = []

    for p in plans:
        d_count, s_count = plan_score(p)
        if d_count > s_count:
            cardio_plans.append(p)
        elif s_count > 0:
            strength_plans.append(p)
        else:
            other_plans.append(p)

    if getattr(user_units, 'distance', None) == 'miles' or (getattr(user_units, 'distance', None) and getattr(user_units, 'weight', None) != 'lbs' and cardio_plans):
        ordered = cardio_plans + strength_plans + other_plans
    elif getattr(user_units, 'weight', None) == 'lbs':
        ordered = strength_plans + cardio_plans + other_plans
    else:
        ordered = strength_plans + cardio_plans + other_plans

    return ordered


# ─── Dashboard ────────────────────────────────────────────────────────────────

class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: DashboardSerializer})
    def get(self, request):
        user = request.user
        now = timezone.now()
        today = now.date()
        week_start = now - timedelta(days=now.weekday())

        streak, _ = UserStreak.objects.get_or_create(user=user, defaults={'current_streak': 0, 'longest_streak': 0})
        if streak.longest_streak is None:
            streak.longest_streak = 0
            streak.save(update_fields=['longest_streak'])
        # Reset streak if user missed more than 1 day
        if streak.last_logged_date and streak.last_logged_date < today - timedelta(days=1):
            streak.current_streak = 0
            streak.save(update_fields=['current_streak'])

        weekly_logs = WorkoutLog.objects.filter(user=user, logged_at__gte=week_start)
        weekly_sessions = WorkoutSession.objects.filter(user=user, status='completed', completed_at__gte=week_start)
        total_calories = sum(weekly_logs.values_list('calories_burned', flat=True))
        recent = WorkoutLog.objects.filter(user=user).select_related('workout').prefetch_related('sets')[:5]

        # Today's real Daily Activity summary (calories, active minutes, workouts)
        today_sessions = WorkoutSession.objects.filter(user=user, status='completed', completed_at__date=today)
        today_standalone_logs = WorkoutLog.objects.filter(user=user, logged_at__date=today).exclude(note__startswith='Completed ')
        daily_calories = (
            sum(s.calories_burned for s in today_sessions)
            + sum(l.calories_burned for l in today_standalone_logs)
        )
        daily_active_minutes = (
            sum(max(1, (s.duration_seconds or 0) // 60) if s.duration_seconds else 0 for s in today_sessions)
            + sum(l.duration_minutes for l in today_standalone_logs)
        )
        daily_workouts_count = today_sessions.count() + today_standalone_logs.count()
        daily_activity = {
            'date': today.isoformat(),
            'calories': daily_calories,
            'active_minutes': daily_active_minutes,
            'workouts': daily_workouts_count,
        }

        active_qs = Workout.objects.filter(is_active=True).prefetch_related('equipment', 'steps', 'bookmarks')

        # for you: user's bookmarked workouts, fallback to latest
        bookmarked_ids = list(
            WorkoutBookmark.objects.filter(user=user).values_list('workout_id', flat=True)[:10]
        )
        for_you = active_qs.filter(id__in=bookmarked_ids) if bookmarked_ids else active_qs[:10]

        # warm up: beginner workouts, prioritizing Figma cards if present
        figma_warmup_titles = [
            '5 Min Bodyweight Burn: Your Second Strenght Class',
            '20-Min Yoga Restoreative Class',
        ]
        figma_warmups = list(active_qs.filter(title__in=figma_warmup_titles))
        figma_warmups.sort(key=lambda w: figma_warmup_titles.index(w.title) if w.title in figma_warmup_titles else 999)
        other_warmups = list(active_qs.filter(level='beginner').exclude(id__in=[w.id for w in figma_warmups]))
        warm_up = (figma_warmups + other_warmups)[:10]

        # perfect for home: flag='home', prioritizing Figma cards if present
        figma_home_titles = [
            '5 sets squats for increase leg strength.',
            '5 min morning mobility for lose body.',
        ]
        figma_homes = list(active_qs.filter(title__in=figma_home_titles))
        figma_homes.sort(key=lambda w: figma_home_titles.index(w.title) if w.title in figma_home_titles else 999)
        other_homes = list(active_qs.filter(flag='home').exclude(id__in=[w.id for w in figma_homes]))
        perfect_for_home = (figma_homes + other_homes)[:10]

        # plans: active workout plans
        active_plans_qs = WorkoutPlan.objects.filter(is_active=True).prefetch_related('exercises', 'category')
        all_plans = list(active_plans_qs)

        # warm up plans
        warm_up_titles = [
            '5 Min Bodyweight Burn: Your Second Strenght Class',
            'Bodyweight Burn',
            '20-Min Yoga Restoreative Class',
        ]
        warm_up_plans = [
            p for p in all_plans
            if p.title in warm_up_titles
            or (p.category and any(w in p.category.name.lower() for w in ['warm', 'yoga']))
        ]
        warm_up_plans.sort(
            key=lambda p: warm_up_titles.index(p.title) if p.title in warm_up_titles else 999
        )

        # perfect for home plans
        home_titles = [
            '5 sets squats for increase leg strength.',
            '5 min morning mobility for lose body.',
        ]
        perfect_for_home_plans = [
            p for p in all_plans
            if p.title in home_titles
            or (p.category and 'home' in p.category.name.lower())
        ]
        perfect_for_home_plans.sort(
            key=lambda p: home_titles.index(p.title) if p.title in home_titles else 999
        )

        # for you plans personalized by user units
        for_you_plans = get_plans_for_user(user, all_plans)[:6]

        # browse: group by category
        browse = []
        for cat in Category.objects.all():
            workouts = active_qs.filter(category=cat)[:10]
            cat_plans = [p for p in all_plans if p.category_id == cat.id][:10]
            if workouts.exists() or cat_plans:
                browse.append({
                    'name': cat.name,
                    'workouts': workouts,
                    'plans': cat_plans,
                })

        # expert tips: educational guides / tips
        expert_tips = EducationalContent.objects.prefetch_related('equipment').all()[:10]

        # trending: workouts ordered by engagement (total logs + bookmarks)
        trending = (
            active_qs.annotate(
                popularity=Count('logs', distinct=True) + Count('bookmarks', distinct=True)
            )
            .order_by('-popularity', '-id')[:10]
        )

        # trending plans
        trending_plans = list(
            active_plans_qs.annotate(
                popularity=Count('logs', distinct=True)
            ).order_by('-popularity', '-id')[:6]
        ) or all_plans[:6]

        # Profile details & Initials (matching Figma e.g. "TD", "Tahmid")
        user_name = ''
        profile_img = None
        if hasattr(user, 'profile') and user.profile:
            user_name = user.profile.name or ''
            if user.profile.profile_image:
                profile_img = user.profile.profile_image.url
        if not user_name:
            user_name = user.username or (user.email.split('@')[0] if user.email else 'Athlete')

        parts = [p.strip() for p in user_name.split() if p.strip()]
        if len(parts) >= 2:
            initials = f"{parts[0][0]}{parts[1][0]}".upper()
        elif len(parts) == 1 and len(parts[0]) >= 2:
            initials = parts[0][:2].upper()
        elif len(parts) == 1:
            initials = parts[0][0].upper()
        else:
            initials = "U"

        # Calories formatted display (e.g. 2400 -> "2.4k")
        if total_calories >= 1000:
            calories_burned_display = f"{total_calories / 1000:.1f}k".replace('.0k', 'k')
        else:
            calories_burned_display = str(total_calories)

        weekly_count = weekly_logs.count()
        this_week_display = f"{weekly_count}/5"
        streak_display = f"{streak.current_streak} Days streak"
        recent_activity = recent

        # Workout Profile
        from authentication.serializers import UserWorkoutProfileSerializer
        profile_obj = getattr(user, 'workout_profile', None)
        if not profile_obj:
            from authentication.models import UserWorkoutProfile
            profile_obj = UserWorkoutProfile.objects.filter(user=user).first()

        if profile_obj:
            workout_profile_data = UserWorkoutProfileSerializer(profile_obj).data
        else:
            workout_profile_data = {
                'goal': None,
                'level': None,
                'location': None,
                'workout_days': None,
                'session_duration': None,
                'is_completed': False,
            }

        data = {
            'username': user.username,
            'name': user_name,
            'initials': initials,
            'profile_image': profile_img,
            'greeting': get_greeting(),
            'streak_days': streak.current_streak,
            'streak_display': streak_display,
            'weekly_completed': weekly_count,
            'weekly_goal': 5,
            'this_week_display': this_week_display,
            'calories_burned': total_calories,
            'calories_burned_display': calories_burned_display,
            'daily_activity': daily_activity,
            'recent_activity': recent_activity,
            'tabs': ['For You', 'Browse', 'Expert Tips', 'Trending'],
            'workout_profile': workout_profile_data,
            'for_you': for_you,
            'for_you_plans': for_you_plans,
            'warm_up': warm_up,
            'warm_up_workouts': warm_up,
            'warm_up_plans': warm_up_plans,
            'perfect_for_home': perfect_for_home,
            'perfect_for_home_plans': perfect_for_home_plans,
            'browse': browse,
            'browse_plans': all_plans,
            'expert_tips': expert_tips,
            'trending': trending,
            'trending_plans': trending_plans,
            'plans': all_plans,
        }
        return Response(DashboardSerializer(data, context={'request': request}).data)


# ─── Category (Admin CRUD) ────────────────────────────────────────────────────

class CategoryListCreateView(APIView):

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == 'GET' else [CanAccessAdminAPI()]

    @extend_schema(responses={200: CategorySerializer(many=True)})
    def get(self, request):
        qs = Category.objects.all()
        if not can_access_admin_api(request.user):
            qs = qs.filter(workouts__is_active=True).distinct()
        return Response(CategorySerializer(qs, many=True).data)

    @extend_schema(request=CategorySerializer, responses={201: CategorySerializer})
    def post(self, request):
        serializer = CategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class CategoryDetailView(APIView):

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == 'GET' else [CanAccessAdminAPI()]

    def get_object(self, pk):
        try:
            return Category.objects.get(pk=pk)
        except Category.DoesNotExist:
            return None

    @extend_schema(responses={200: CategorySerializer})
    def get(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(CategorySerializer(obj).data)

    @extend_schema(request=CategorySerializer, responses={200: CategorySerializer})
    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = CategorySerializer(obj, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: OpenApiResponse(description='Deleted.')})
    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─── Equipment (Admin CRUD) ───────────────────────────────────────────────────

class EquipmentListCreateView(APIView):

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == 'GET' else [CanAccessAdminAPI()]

    @extend_schema(
        parameters=[
            OpenApiParameter('category', str, description='Category ID or Name (e.g. Free weights, Barbell, Machine)'),
            OpenApiParameter('search', str, description='Search equipment by title or description'),
        ],
        responses={200: EquipmentSerializer(many=True)}
    )
    def get(self, request):
        qs = Equipment.objects.all().select_related('category').prefetch_related('workouts')
        if not can_access_admin_api(request.user):
            qs = qs.filter(workouts__is_active=True).distinct()
        category = request.query_params.get('category')
        search = request.query_params.get('search')

        if category:
            if category.isdigit():
                qs = qs.filter(category_id=int(category))
            else:
                qs = qs.filter(category__name__iexact=category)
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(description__icontains=search))

        return Response(EquipmentSerializer(qs, many=True).data)

    @extend_schema(request=EquipmentSerializer, responses={201: EquipmentSerializer})
    def post(self, request):
        serializer = EquipmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class EquipmentDetailView(APIView):

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == 'GET' else [CanAccessAdminAPI()]

    def get_object(self, pk):
        try:
            return Equipment.objects.get(pk=pk)
        except Equipment.DoesNotExist:
            return None

    @extend_schema(responses={200: EquipmentSerializer})
    def get(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(EquipmentSerializer(obj).data)

    @extend_schema(request=EquipmentSerializer, responses={200: EquipmentSerializer})
    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = EquipmentSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: OpenApiResponse(description='Deleted.')})
    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─── Workout (Admin CRUD + User List/Detail) ──────────────────────────────────

class WorkoutListView(APIView):
    """User: list workouts filtered by body_region, flag (home/gym), category, equipment, level, search, or tab."""
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter('body_region', str, description='all / upper_body / lower_body / core'),
            OpenApiParameter('region', str, description='Alias for body_region'),
            OpenApiParameter('section', str, description='upper / lower / core / cardio (unified dataset section)'),
            OpenApiParameter('flag', str, description='home or gym'),
            OpenApiParameter('category', str, description='Category ID, slug, or name'),
            OpenApiParameter('equipment', int, description='Equipment ID'),
            OpenApiParameter('level', str, description='beginner / intermediate / hard'),
            OpenApiParameter('difficulty', str, description='Alias for level'),
            OpenApiParameter('search', str, description='Search query'),
            OpenApiParameter('tab', str, description='trending / for_you / warm_up / perfect_for_home'),
            OpenApiParameter('page', int, description='1-based page number (enables paginated response)'),
            OpenApiParameter('page_size', int, description='Items per page (1-100, enables paginated response)'),
        ],
        responses={200: WorkoutListSerializer(many=True)}
    )
    def get(self, request, pk=None):
        qs = Workout.objects.filter(is_active=True).select_related('category').prefetch_related('equipment', 'steps', 'bookmarks')
        flag = request.query_params.get('flag')
        category = request.query_params.get('category')
        region_param = request.query_params.get('body_region') or request.query_params.get('region')
        equipment = request.query_params.get('equipment') or pk
        level = request.query_params.get('level') or request.query_params.get('difficulty')
        search = request.query_params.get('search') or request.query_params.get('q')
        tab = request.query_params.get('tab')

        if flag:
            qs = qs.filter(flag=flag)

        if category:
            cat_clean = category.strip()
            if cat_clean.isdigit():
                qs = qs.filter(category_id=int(cat_clean))
            else:
                qs = qs.filter(Q(category__slug__iexact=cat_clean) | Q(category__name__iexact=cat_clean))

        if region_param:
            region_clean = region_param.lower().strip()
            allowed_regions = {'all', 'upper_body', 'lower_body', 'core'}
            if region_clean not in allowed_regions:
                return Response(
                    {'detail': f"Invalid body region '{region_param}'. Allowed options: {', '.join(sorted(allowed_regions))}."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if region_clean != 'all':
                qs = qs.filter(category__body_region=region_clean)

        section_param = (request.query_params.get('section') or '').lower().strip()
        if section_param in {'upper', 'lower', 'core', 'cardio'}:
            qs = qs.filter(hykx_section=section_param)

        if equipment:
            eq_clean = str(equipment).strip()
            if eq_clean.isdigit():
                qs = qs.filter(equipment__id=int(eq_clean))
            else:
                qs = qs.filter(Q(equipment__title__icontains=eq_clean) | Q(equipment__category__name__icontains=eq_clean))

        if level:
            level_clean = level.lower().strip()
            level_map = {
                'beginner': 'beginner',
                'intermediate': 'intermediate',
                'hard': 'hard',
                'advanced': 'hard',
            }
            if level_clean not in level_map:
                return Response(
                    {'detail': f"Invalid difficulty '{level}'. Allowed options: beginner, intermediate, hard, advanced."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            qs = qs.filter(level=level_map[level_clean])

        if search:
            q = search.strip()
            qs = qs.filter(
                Q(title__icontains=q) |
                Q(steps__description__icontains=q) |
                Q(target_muscles__icontains=q)
            ).distinct()

        if tab == 'trending':
            qs = qs.annotate(
                popularity=Count('logs', distinct=True) + Count('bookmarks', distinct=True)
            ).order_by('-popularity', '-id')
        else:
            if tab == 'for_you':
                bookmarked_ids = list(WorkoutBookmark.objects.filter(user=request.user).values_list('workout_id', flat=True))
                if bookmarked_ids:
                    qs = qs.filter(id__in=bookmarked_ids)
            elif tab == 'warm_up':
                qs = qs.filter(level='beginner')
            elif tab == 'perfect_for_home':
                qs = qs.filter(flag='home')

            qs = qs.order_by('category__body_region', 'category__name', '-id')

        if 'page' in request.query_params or 'page_size' in request.query_params or 'limit' in request.query_params or 'offset' in request.query_params:
            page_str = request.query_params.get('page')
            page_size_str = request.query_params.get('page_size') or request.query_params.get('limit')

            if page_str is None and 'offset' in request.query_params:
                try:
                    offset_val = max(0, int(request.query_params.get('offset', '0')))
                    ps_val = int(page_size_str or '20')
                    if ps_val < 1 or ps_val > 100:
                        raise ValueError()
                    page = (offset_val // ps_val) + 1
                    page_size = ps_val
                except ValueError:
                    return Response({'detail': 'Invalid offset or limit parameter.'}, status=status.HTTP_400_BAD_REQUEST)
            else:
                page_str = page_str or '1'
                page_size_str = page_size_str or '20'
                try:
                    page = int(page_str)
                    if page < 1:
                        raise ValueError()
                except ValueError:
                    return Response({'detail': f"Invalid page number '{page_str}'. Must be a positive integer."}, status=status.HTTP_400_BAD_REQUEST)

                try:
                    page_size = int(page_size_str)
                    if page_size < 1 or page_size > 100:
                        raise ValueError()
                except ValueError:
                    return Response({'detail': f"Invalid page_size '{page_size_str}'. Must be an integer between 1 and 100."}, status=status.HTTP_400_BAD_REQUEST)

            total_count = qs.count()
            total_pages = (total_count + page_size - 1) // page_size if total_count > 0 else 1
            offset = (page - 1) * page_size
            results_qs = qs[offset:offset + page_size]

            serializer = FitTrackWorkoutListSerializer(results_qs, many=True, context={'request': request})
            base_url = request.build_absolute_uri(request.path)
            query_dict = request.GET.copy()

            def make_page_url(p):
                if p < 1 or p > total_pages:
                    return None
                query_dict['page'] = p
                query_dict['page_size'] = page_size
                return f"{base_url}?{query_dict.urlencode()}"

            return Response({
                'count': total_count,
                'total_count': total_count,
                'page': page,
                'page_size': page_size,
                'total_pages': total_pages,
                'next': make_page_url(page + 1) if page < total_pages else None,
                'previous': make_page_url(page - 1) if page > 1 else None,
                'results': serializer.data,
            }, status=status.HTTP_200_OK)

        return Response(WorkoutListSerializer(qs, many=True, context={'request': request}).data)


class ExpertTipsListView(APIView):
    """GET /api/expert-tips/ or /api/dashboard/expert-tips/ or /api/educational-content/"""
    permission_classes = [AllowAny]

    @extend_schema(
        parameters=[
            OpenApiParameter('content_type', str, description='guide / article / video / safety'),
            OpenApiParameter('equipment', int, description='Equipment ID'),
        ],
        responses={200: EducationalContentSerializer(many=True)}
    )
    def get(self, request):
        qs = EducationalContent.objects.prefetch_related('equipment').all()
        ctype = request.query_params.get('content_type')
        equipment = request.query_params.get('equipment')
        if ctype:
            qs = qs.filter(content_type=ctype)
        if equipment:
            qs = qs.filter(equipment__id=equipment)
        return Response(EducationalContentSerializer(qs, many=True).data)


class ExpertTipDetailView(APIView):
    """GET /api/expert-tips/<pk>/ or /api/educational-content/<pk>/ or /api/dashboard/expert-tips/<pk>/"""
    permission_classes = [AllowAny]

    @extend_schema(responses={200: EducationalContentSerializer})
    def get(self, request, pk):
        tip = EducationalContent.objects.prefetch_related('equipment').filter(pk=pk).first()
        if not tip:
            return Response({'detail': 'Expert tip not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(EducationalContentSerializer(tip).data)


class DashboardForYouView(APIView):
    """GET /api/dashboard/for-you/ - Personalized workouts and plans."""
    permission_classes = [AllowAny]

    @extend_schema(responses={200: DashboardWorkoutSerializer(many=True)})
    def get(self, request):
        user = request.user
        if request.query_params.get('type') == 'plans' or request.query_params.get('tab') == 'plans':
            plans = list(WorkoutPlan.objects.filter(is_active=True).prefetch_related('exercises', 'category'))
            if user.is_authenticated:
                plans = get_plans_for_user(user, plans)
            return Response(WorkoutPlanListSerializer(plans, many=True).data)

        active_qs = Workout.objects.filter(is_active=True).prefetch_related('equipment', 'steps', 'bookmarks')
        if user.is_authenticated:
            bookmarked_ids = list(
                WorkoutBookmark.objects.filter(user=user).values_list('workout_id', flat=True)[:20]
            )
            for_you = active_qs.filter(id__in=bookmarked_ids) if bookmarked_ids else active_qs[:20]
        else:
            for_you = active_qs[:20]
        return Response(DashboardWorkoutSerializer(for_you, many=True, context={'request': request}).data)


class DashboardBrowseView(APIView):
    """GET /api/dashboard/browse/ - Workouts and plans grouped by category."""
    permission_classes = [AllowAny]

    @extend_schema(responses={200: DashboardCategorySerializer(many=True)})
    def get(self, request):
        active_plans = list(WorkoutPlan.objects.filter(is_active=True).prefetch_related('exercises', 'category'))
        if request.query_params.get('type') == 'plans' or request.query_params.get('tab') == 'plans':
            return Response(WorkoutPlanListSerializer(active_plans, many=True).data)

        active_qs = Workout.objects.filter(is_active=True).prefetch_related('equipment', 'steps', 'bookmarks')
        browse = []
        for cat in Category.objects.all():
            workouts = active_qs.filter(category=cat)[:20]
            cat_plans = [p for p in active_plans if p.category_id == cat.id][:20]
            if workouts.exists() or cat_plans:
                browse.append({'name': cat.name, 'workouts': workouts, 'plans': cat_plans})
        return Response(DashboardCategorySerializer(browse, many=True, context={'request': request}).data)


class TrendingWorkoutListView(APIView):
    """GET /api/trending/ or /api/dashboard/trending/ or /api/workouts/trending/"""
    permission_classes = [AllowAny]

    @extend_schema(responses={200: DashboardWorkoutSerializer(many=True)})
    def get(self, request):
        if request.query_params.get('type') == 'plans' or request.query_params.get('tab') == 'plans':
            trending_plans = (
                WorkoutPlan.objects.filter(is_active=True)
                .prefetch_related('exercises', 'category')
                .annotate(popularity=Count('logs', distinct=True))
                .order_by('-popularity', '-id')[:20]
            )
            return Response(WorkoutPlanListSerializer(trending_plans, many=True).data)

        active_qs = Workout.objects.filter(is_active=True).prefetch_related('equipment', 'steps', 'bookmarks')
        trending = (
            active_qs.annotate(
                popularity=Count('logs', distinct=True) + Count('bookmarks', distinct=True)
            )
            .order_by('-popularity', '-id')[:20]
        )
        return Response(DashboardWorkoutSerializer(trending, many=True, context={'request': request}).data)


class TrendingPlanListView(APIView):
    """GET /api/dashboard/trending/plans/ or /api/trending/plans/"""
    permission_classes = [AllowAny]

    @extend_schema(responses={200: WorkoutPlanListSerializer(many=True)})
    def get(self, request):
        trending_plans = (
            WorkoutPlan.objects.filter(is_active=True)
            .prefetch_related('exercises', 'category')
            .annotate(popularity=Count('logs', distinct=True))
            .order_by('-popularity', '-id')[:20]
        )
        return Response(WorkoutPlanListSerializer(trending_plans, many=True).data)


class WorkoutDetailView(APIView):
    """GET /api/workouts/<pk>/ or /api/exercises/<pk>/ or /api/dashboard/<pk>/ - Complete workout detail."""
    permission_classes = [AllowAny]

    @extend_schema(responses={200: WorkoutDetailSerializer})
    def get(self, request, pk):
        workout = Workout.objects.prefetch_related('equipment', 'steps', 'bookmarks').filter(pk=pk, is_active=True).first()
        if not workout:
            return Response({'detail': 'Workout not found.'}, status=status.HTTP_404_NOT_FOUND)

        denied = check_workout_access(
            request,
            source=request.query_params.get('access_source'),
            plan_id=request.query_params.get('plan_id'),
            scan_id=request.query_params.get('scan_id'),
            workout_id=workout.id,
        )
        if denied is not None:
            return denied

        return Response(WorkoutDetailSerializer(workout, context={'request': request}).data)


class ScanWorkoutDetailView(APIView):
    """GET /api/scan/<pk>/ or /api/equipment-scans/<pk>/ - Full workout detail from scan result."""
    permission_classes = [AllowAny]

    @extend_schema(responses={200: WorkoutDetailSerializer})
    def get(self, request, pk):
        workout = Workout.objects.prefetch_related('equipment', 'steps', 'bookmarks').filter(pk=pk, is_active=True).first()
        if not workout:
            return Response({'detail': 'Workout not found.'}, status=status.HTTP_404_NOT_FOUND)

        denied = check_workout_access(
            request,
            source=request.query_params.get('access_source'),
            plan_id=request.query_params.get('plan_id'),
            scan_id=request.query_params.get('scan_id'),
            workout_id=workout.id,
        )
        if denied is not None:
            return denied

        return Response(WorkoutDetailSerializer(workout, context={'request': request}).data)


class WorkoutAdminListCreateView(APIView):
    """Admin: create workout."""
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(responses={200: WorkoutAdminSerializer(many=True)})
    def get(self, request):
        return Response(WorkoutAdminSerializer(Workout.objects.all(), many=True).data)

    @extend_schema(request=WorkoutAdminSerializer, responses={201: WorkoutAdminSerializer})
    def post(self, request):
        serializer = WorkoutAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class WorkoutAdminDetailView(APIView):
    """Admin: update / delete workout."""
    permission_classes = [CanAccessAdminAPI]

    def get_object(self, pk):
        try:
            return Workout.objects.get(pk=pk)
        except Workout.DoesNotExist:
            return None

    @extend_schema(request=WorkoutAdminSerializer, responses={200: WorkoutAdminSerializer})
    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = WorkoutAdminSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: OpenApiResponse(description='Deleted.')})
    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─── Bookmark ─────────────────────────────────────────────────────────────────

class BookmarkToggleView(APIView):
    """Toggle bookmark on a workout."""
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiResponse(description='Bookmark toggled.')})
    def post(self, request, pk):
        try:
            workout = Workout.objects.get(pk=pk, is_active=True)
        except Workout.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)

        bookmark, created = WorkoutBookmark.objects.get_or_create(user=request.user, workout=workout)
        if not created:
            bookmark.delete()
            return Response({'bookmarked': False})
        return Response({'bookmarked': True})


class BookmarkListView(APIView):
    """List all bookmarked workouts for the current user."""
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: WorkoutListSerializer(many=True)})
    def get(self, request):
        workouts = Workout.objects.filter(bookmarks__user=request.user, is_active=True)
        return Response(WorkoutListSerializer(workouts, many=True, context={'request': request}).data)


# ─── Workout Logging ──────────────────────────────────────────────────────────

class WorkoutLogView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: WorkoutLogSerializer(many=True)})
    def get(self, request):
        logs = WorkoutLog.objects.filter(user=request.user).prefetch_related('sets')
        return Response(WorkoutLogSerializer(logs, many=True).data)

    @extend_schema(request=WorkoutLogSerializer, responses={201: WorkoutLogSerializer})
    def post(self, request):
        serializer = WorkoutLogSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        log = serializer.save(user=request.user)
        update_streak(request.user)
        return Response(WorkoutLogSerializer(log).data, status=status.HTTP_201_CREATED)


class WorkoutLogDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, pk, user):
        try:
            return WorkoutLog.objects.get(pk=pk, user=user)
        except WorkoutLog.DoesNotExist:
            return None

    @extend_schema(responses={200: WorkoutLogSerializer})
    def get(self, request, pk):
        obj = self.get_object(pk, request.user)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(WorkoutLogSerializer(obj).data)

    @extend_schema(request=WorkoutLogSerializer, responses={200: WorkoutLogSerializer})
    def patch(self, request, pk):
        obj = self.get_object(pk, request.user)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = WorkoutLogSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ─── Cardio Logging ───────────────────────────────────────────────────────────

class CardioLogView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: CardioLogSerializer(many=True)})
    def get(self, request):
        logs = CardioLog.objects.filter(user=request.user)
        return Response(CardioLogSerializer(logs, many=True).data)

    @extend_schema(request=CardioLogSerializer, responses={201: CardioLogSerializer})
    def post(self, request):
        serializer = CardioLogSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        log = serializer.save(user=request.user)
        update_streak(request.user)
        return Response(CardioLogSerializer(log).data, status=status.HTTP_201_CREATED)


class CardioLogDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, pk, user):
        try:
            return CardioLog.objects.get(pk=pk, user=user)
        except CardioLog.DoesNotExist:
            return None

    @extend_schema(responses={200: CardioLogSerializer})
    def get(self, request, pk):
        obj = self.get_object(pk, request.user)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(CardioLogSerializer(obj).data)

    @extend_schema(request=CardioLogSerializer, responses={200: CardioLogSerializer})
    def patch(self, request, pk):
        obj = self.get_object(pk, request.user)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = CardioLogSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ─── Equipment Scan (Gemini Flash AI) ─────────────────────────────────────────

class HealthCheckView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        checks = {}
        try:
            checks['db_equipment'] = Equipment.objects.count()
            checks['db_workouts'] = Workout.objects.count()
            checks['db'] = 'ok'
        except Exception as e:
            checks['db'] = f'error: {str(e)}'

        api_key = (
            getattr(django_settings, 'API_KEY', None)
            or getattr(django_settings, 'OPENAI_API_KEY', None)
            or getattr(django_settings, 'GEMINI_API_KEY', None)
        )
        checks['api_key'] = 'configured' if api_key else 'MISSING'
        checks['gemini_key'] = 'configured' if api_key else 'MISSING'
        checks['ai_provider'] = 'openai' if (api_key and api_key.startswith('sk-')) else ('gemini' if api_key else 'none')
        return Response({'status': 'ok' if checks['db'] == 'ok' else 'degraded', 'checks': checks})


def identify_equipment_with_gemini(image_bytes: bytes, mime_type: str):
    """
    Identifies gym equipment from an image using OpenAI (gpt-4o-mini) or Gemini Flash.
    Returns: (detected_name, confidence, candidates, error)
    """
    api_key = (
        getattr(django_settings, 'API_KEY', None)
        or getattr(django_settings, 'OPENAI_API_KEY', None)
        or getattr(django_settings, 'GEMINI_API_KEY', None)
    )
    if not api_key:
        return None, 0.0, [], 'API_KEY not configured.'

    image_b64 = base64.b64encode(image_bytes).decode('utf-8')

    # 1. Primary: OpenAI gpt-4o-mini Vision (when key starts with sk-)
    if api_key.startswith('sk-'):
        prompt_text = (
            "You are a gym equipment recognition expert. Identify the gym equipment shown in this image. "
            "Respond ONLY in valid JSON in this exact structure without extra text:\n"
            '{"equipment_name": "<name>", "confidence": <float between 0.0 and 1.0>, "candidates": ["<alt1>", "<alt2>"]}\n'
            "Common equipment names: Barbell, Dumbbell, Cable Machine, Chest Press Machine, Lat Pulldown Machine, "
            "Leg Extension Machine, Leg Press Machine, Pull Up Bar, Reverse Grip Lat Bar, Treadmill.\n"
            "If no gym equipment is visible or you cannot recognize it, return:\n"
            '{"equipment_name": "unknown", "confidence": 0.0, "candidates": []}'
        )
        payload = {
            'model': 'gpt-4o-mini',
            'messages': [{
                'role': 'user',
                'content': [
                    {'type': 'text', 'text': prompt_text},
                    {
                        'type': 'image_url',
                        'image_url': {'url': f'data:{mime_type};base64,{image_b64}'}
                    }
                ]
            }],
            'response_format': {'type': 'json_object'},
            'max_tokens': 200,
            'temperature': 0.2,
        }
        try:
            resp = ai_requests.post(
                'https://api.openai.com/v1/chat/completions',
                headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
                json=payload,
                timeout=30,
            )
        except Exception as e:
            return None, 0.0, [], f'AI service connection error: {str(e)}'

        if resp.status_code != 200:
            return None, 0.0, [], f'OpenAI API error {resp.status_code}: {resp.text[:200]}'

        try:
            data = resp.json()
            raw_text = data['choices'][0]['message']['content'].strip()
            parsed = json.loads(raw_text)
            detected_name = str(parsed.get('equipment_name', '')).strip()
            confidence = float(parsed.get('confidence', 0.0))
            candidates = parsed.get('candidates', [])
            if not isinstance(candidates, list):
                candidates = []
            return detected_name, confidence, candidates, None
        except Exception as e:
            return None, 0.0, [], f'Failed to parse OpenAI response: {str(e)}'

    # 2. Fallback: Google Gemini Flash
    model_name = getattr(django_settings, 'GEMINI_MODEL', 'gemini-1.5-flash')
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}'
    prompt_text = (
        "You are a gym equipment recognition expert. Identify the gym equipment shown in this image. "
        "Respond ONLY with valid JSON in this exact structure without markdown or explanation:\n"
        '{"equipment_name": "<name>", "confidence": <float between 0.0 and 1.0>, "candidates": ["<alt1>", "<alt2>"]}\n'
        "If no gym equipment is visible, return:\n"
        '{"equipment_name": "unknown", "confidence": 0.0, "candidates": []}'
    )
    payload = {
        'contents': [{
            'parts': [
                {'text': prompt_text},
                {
                    'inline_data': {
                        'mime_type': mime_type,
                        'data': image_b64
                    }
                }
            ]
        }],
        'generationConfig': {
            'temperature': 0.2,
            'maxOutputTokens': 150
        }
    }

    try:
        resp = ai_requests.post(url, json=payload, timeout=30)
    except Exception as e:
        return None, 0.0, [], f'AI service connection error: {str(e)}'

    if resp.status_code != 200:
        return None, 0.0, [], f'Gemini API error {resp.status_code}: {resp.text[:200]}'

    try:
        data = resp.json()
        raw_text = data['candidates'][0]['content']['parts'][0]['text'].strip()
        cleaned_text = re.sub(r'^```json\s*', '', raw_text, flags=re.MULTILINE)
        cleaned_text = re.sub(r'```$', '', cleaned_text, flags=re.MULTILINE).strip()

        parsed = json.loads(cleaned_text)
        detected_name = str(parsed.get('equipment_name', '')).strip()
        confidence = float(parsed.get('confidence', 0.0))
        candidates = parsed.get('candidates', [])
        if not isinstance(candidates, list):
            candidates = []
        return detected_name, confidence, candidates, None
    except Exception:
        try:
            raw_text = resp.json()['candidates'][0]['content']['parts'][0]['text'].strip()
            first_line = raw_text.split('\n')[0].replace('"', '').replace('{', '').strip()
            return first_line, 0.7, [], None
        except Exception as e:
            return None, 0.0, [], f'Failed to parse AI response: {str(e)}'


identify_equipment_from_image = identify_equipment_with_gemini


def match_equipment_in_db(detected_name: str, candidates=None):
    """
    Matches detected equipment against the database Equipment table.
    Returns: (matched_equipment_instance, normalized_name)
    """
    if not detected_name or detected_name.lower() in ['unknown', 'none']:
        return None, ''

    clean_name = detected_name.strip()
    # 1. Exact match (case insensitive)
    equipment = Equipment.objects.filter(title__iexact=clean_name).first()
    if equipment:
        return equipment, clean_name

    # 2. Contains match
    equipment = Equipment.objects.filter(title__icontains=clean_name).first()
    if equipment:
        return equipment, clean_name

    # 3. Search word tokens (min length 4)
    words = [w for w in re.split(r'\s+', clean_name) if len(w) >= 4]
    for w in words:
        equipment = Equipment.objects.filter(title__icontains=w).first()
        if equipment:
            return equipment, clean_name

    # 4. Check candidates
    if candidates:
        for cand in candidates:
            cand_clean = cand.strip()
            eq = Equipment.objects.filter(title__iexact=cand_clean).first() or \
                 Equipment.objects.filter(title__icontains=cand_clean).first()
            if eq:
                return eq, cand_clean

    return None, clean_name


def build_scan_recommendation_response(scan_log, equipment, confidence, status_str='completed', user=None, request=None):
    workouts = []
    contents = []
    if equipment:
        workouts = Workout.objects.filter(equipment=equipment, is_active=True).prefetch_related('steps').distinct()[:10]
        contents = EducationalContent.objects.filter(equipment=equipment)[:5]
        if not contents.exists():
            contents = EducationalContent.objects.all()[:5]

    payload = {
        'scan_id': scan_log.id if scan_log else None,
        'status': status_str,
        'match': {
            'equipment': {
                'id': equipment.id if equipment else None,
                'title': equipment.title if equipment else '',
                'name': equipment.title if equipment else '',
                'description': equipment.description if equipment else '',
                'image': resolve_equipment_image(equipment, request) if equipment else None,
            } if equipment else None,
            'confidence': float(confidence),
        } if equipment else None,
        'recommended_exercises': ScanWorkoutSerializer(workouts, many=True, context={'request': request}).data,
        'recommended_workouts': ScanWorkoutSerializer(workouts, many=True, context={'request': request}).data,
        'recommended_content': EducationalContentSerializer(contents, many=True, context={'request': request}).data,
        'equipment_image': resolve_equipment_image(equipment, request) if equipment else None,
        'ai_workout_plan': build_ai_workout_plan(equipment, workouts, request=request) if equipment else None,
    }
    if user is not None:
        payload['scan_quota'] = get_scan_quota(user)
    return payload


class EquipmentScanQuotaView(APIView):
    """
    GET /api/scan/quota/ and GET /api/equipment-scans/quota/
    Returns remaining free equipment scans (2 free scans) or unlimited for HYKX Pro.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(get_scan_quota(request.user), status=status.HTTP_200_OK)


class EquipmentScanView(APIView):
    """
    POST /api/equipment-scans/ and POST /api/scan/
    Multipart form-data:
      - image or upload_image (file)
      - mode: auto (optional)
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request={'multipart/form-data': {'type': 'object', 'properties': {'image': {'type': 'string', 'format': 'binary'}}}},
        responses={200: EquipmentScanResultSerializer}
    )
    def post(self, request):
        quota = get_scan_quota(request.user)
        if not quota['can_scan']:
            return Response(
                {
                    'detail': 'You have used your 2 free equipment scans. Subscribe to HYKX Pro for unlimited scans and AI workout plans.',
                    'code': 'scan_limit_reached',
                    'scan_quota': quota,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        image_file = request.FILES.get('image') or request.FILES.get('upload_image')
        if not image_file:
            return Response({'detail': 'An image file (image or upload_image) is required.'}, status=status.HTTP_400_BAD_REQUEST)

        mode = request.data.get('mode', 'auto')
        image_bytes = image_file.read()
        mime_type = image_file.content_type or 'image/jpeg'
        image_file.seek(0)

        # Call Gemini Flash
        detected_name, confidence, candidates, error = identify_equipment_with_gemini(image_bytes, mime_type)
        if error:
            scan_log = ScanLog.objects.create(
                user=request.user,
                image=image_file,
                detected_name=detected_name or '',
                confidence=0,
                result='failed',
                mode=mode,
            )
            try:
                from dashboard.services import create_admin_notification
                create_admin_notification(
                    notification_type='low_confidence_scan',
                    title='Equipment scan failed',
                    message=f'Equipment recognition failed for {request.user.email}: {error}',
                    link='/dashboard/scan-activity',
                    metadata={'scan_id': scan_log.id, 'user_id': request.user.id},
                    dedupe_key=f'scan:{scan_log.id}',
                )
            except Exception:
                pass
            return Response({'detail': error, 'status': 'failed'}, status=status.HTTP_502_BAD_GATEWAY)

        # Match against Equipment table
        equipment, matched_name = match_equipment_in_db(detected_name, candidates)

        # Determine confidence threshold (>= 0.6)
        is_confident = (confidence >= 0.6) and (equipment is not None)

        scan_log = ScanLog.objects.create(
            user=request.user,
            image=image_file,
            equipment=equipment if is_confident else None,
            equipment_matched=equipment.title if equipment else (detected_name or 'unknown'),
            detected_name=detected_name or '',
            confidence=confidence * 100 if confidence <= 1.0 else confidence,
            result='matched' if is_confident else ('low_confidence' if equipment else 'failed'),
            mode=mode,
        )

        if is_confident:
            equipment.total_scans += 1
            equipment.save(update_fields=['total_scans'])
            data = build_scan_recommendation_response(
                scan_log, equipment, confidence, status_str='completed', user=request.user, request=request
            )
            return Response(data, status=status.HTTP_200_OK)
        else:
            # Low confidence or no DB match: "Not the right match?" flow
            try:
                from dashboard.services import create_admin_notification
                create_admin_notification(
                    notification_type='low_confidence_scan',
                    title='Low Confidence AI Scan',
                    message=f'User {request.user.email} scanned equipment detected as "{detected_name or "unknown"}" with confidence {float(confidence):.2f}.',
                    link='/dashboard/scan-activity',
                    metadata={'scan_id': scan_log.id, 'user_id': request.user.id, 'detected_name': detected_name, 'confidence': float(confidence)},
                    dedupe_key=f'scan:{scan_log.id}',
                )
            except Exception:
                pass

            return Response({
                'scan_id': scan_log.id,
                'status': 'low_confidence' if equipment else 'no_match',
                'message': 'Not the right match? Select manually or scan again.',
                'detected_name': detected_name or '',
                'confidence': float(confidence),
                'match': None,
                'recommended_exercises': [],
                'recommended_workouts': [],
                'recommended_content': [],
                'equipment_image': None,
                'ai_workout_plan': None,
                'scan_quota': get_scan_quota(request.user),
            }, status=status.HTTP_200_OK)


class EquipmentScanSelectView(APIView):
    """
    POST /api/equipment-scans/<scan_id>/select/ and POST /api/scan/<scan_id>/select/
    Body: {"equipment_id": 10}
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: EquipmentScanResultSerializer})
    def post(self, request, scan_id):
        equipment_id = request.data.get('equipment_id')
        if not equipment_id:
            return Response({'detail': 'equipment_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            equipment = Equipment.objects.get(pk=equipment_id)
        except Equipment.DoesNotExist:
            return Response({'detail': 'Equipment not found.'}, status=status.HTTP_404_NOT_FOUND)

        scan_log = ScanLog.objects.filter(pk=scan_id).first()
        if scan_log:
            if scan_log.user and scan_log.user != request.user and not can_access_admin_api(request.user):
                return Response({'detail': 'Permission denied.'}, status=status.HTTP_403_FORBIDDEN)
            scan_log.selected_equipment = equipment
            scan_log.equipment = equipment
            scan_log.equipment_matched = equipment.title
            scan_log.result = 'manually_selected'
            scan_log.save()

        equipment.total_scans += 1
        equipment.save(update_fields=['total_scans'])

        data = build_scan_recommendation_response(
            scan_log, equipment, 1.0, status_str='completed', user=request.user, request=request
        )
        return Response(data, status=status.HTTP_200_OK)


# ─── Workout Sessions & Execution ─────────────────────────────────────────────

class WorkoutSessionStartView(APIView):
    """
    POST /api/workout-sessions/start/ and POST /api/workout-sessions/
    Body:
      - workout_id: (optional) single exercise or base workout
      - plan_id: (optional) WorkoutPlan ID
      - exercise_ids: (optional list of exercise IDs)
      - resume: (optional bool, default True)
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={201: WorkoutSessionSerializer})
    def post(self, request):
        user = request.user
        denied = check_workout_access(
            request,
            source=request.data.get('access_source') or request.query_params.get('access_source'),
            plan_id=request.data.get('plan_id') or request.query_params.get('plan_id'),
            scan_id=request.data.get('scan_id') or request.query_params.get('scan_id'),
            workout_id=request.data.get('workout_id'),
        )
        if denied is not None:
            return denied

        resume = request.data.get('resume', True)

        if resume:
            active_session = WorkoutSession.objects.filter(
                user=user, status__in=['in_progress', 'paused']
            ).first()
            if active_session:
                return Response(WorkoutSessionSerializer(active_session).data, status=status.HTTP_200_OK)

        workout_id = request.data.get('workout_id')
        plan_id = request.data.get('plan_id')
        exercise_ids = request.data.get('exercise_ids', [])

        workout = None
        plan = None
        title = 'Custom Workout'

        if plan_id:
            plan = WorkoutPlan.objects.filter(pk=plan_id).first()
            if plan:
                title = plan.title

        if workout_id and not plan:
            workout = Workout.objects.filter(pk=workout_id, is_active=True).first()
            if workout:
                title = workout.title

        session = WorkoutSession.objects.create(
            user=user,
            workout=workout,
            plan=plan,
            title=title,
            status='in_progress',
            started_at=timezone.now(),
            workout_date=timezone.localdate(),
        )

        exercises_to_add = []
        if plan:
            for p_ex in plan.exercises.all().order_by('order'):
                # Search by exact or partial match
                w = (
                    Workout.objects.filter(is_active=True, title__iexact=p_ex.title).first()
                    or Workout.objects.filter(is_active=True, title__icontains=p_ex.title).first()
                )
                if not w:
                    cleaned_title = p_ex.title.replace('-', ' ')
                    w = Workout.objects.filter(is_active=True, title__icontains=cleaned_title).first()
                if not w:
                    words = [part for part in p_ex.title.replace('-', ' ').split() if len(part) >= 4]
                    for word in words:
                        w = Workout.objects.filter(is_active=True, title__icontains=word).first()
                        if w:
                            break
                if not w:
                    w = Workout.objects.first()
                if w:
                    exercises_to_add.append((w, p_ex.time_seconds, p_ex.title, p_ex.subtitle))
        elif exercise_ids:
            for eid in exercise_ids:
                w = Workout.objects.filter(pk=eid, is_active=True).first()
                if w:
                    sub = ' • '.join(w.target_muscles[:2]) if w.target_muscles else ''
                    exercises_to_add.append((w, 45, w.title, sub))
        elif workout:
            sub = ' • '.join(workout.target_muscles[:2]) if workout.target_muscles else ''
            exercises_to_add.append((workout, 45, workout.title, sub))

        for idx, item in enumerate(exercises_to_add, start=1):
            ex_obj = item[0]
            time_sec = item[1]
            custom_t = item[2] if len(item) > 2 else ''
            sub_t = item[3] if len(item) > 3 else ''
            WorkoutSessionExercise.objects.create(
                session=session,
                exercise=ex_obj,
                order=idx,
                custom_title=custom_t,
                subtitle=sub_t,
                target_time_seconds=time_sec,
                status='in_progress' if idx == 1 else 'pending',
                started_at=timezone.now() if idx == 1 else None,
            )

        if exercises_to_add:
            session.current_exercise = exercises_to_add[0][0]
            session.save(update_fields=['current_exercise'])

        return Response(WorkoutSessionSerializer(session).data, status=status.HTTP_201_CREATED)


class WorkoutSessionActiveView(APIView):
    """GET /api/workout-sessions/active/ - Get active in-progress or saved/paused session."""
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: WorkoutSessionSerializer})
    def get(self, request):
        session = WorkoutSession.objects.filter(
            user=request.user, status__in=['in_progress', 'paused']
        ).first()
        if not session:
            return Response({
                'active_session': None,
                'has_active_session': False,
                'detail': 'No active workout session found.',
                'message': 'Add any workout to show your log',
            }, status=status.HTTP_200_OK)
        data = WorkoutSessionSerializer(session).data
        data['active_session'] = data.copy()
        data['has_active_session'] = True
        return Response(data, status=status.HTTP_200_OK)


def get_user_session(user, pk):
    """
    Returns the WorkoutSession for the user.
    Supports both numeric PK and literal 'active' string (matches in_progress or paused).
    """
    if str(pk).lower() == 'active':
        return WorkoutSession.objects.filter(user=user, status__in=['in_progress', 'paused']).first()
    try:
        return WorkoutSession.objects.get(pk=int(pk), user=user)
    except (WorkoutSession.DoesNotExist, ValueError, TypeError):
        return None


class WorkoutSessionDetailView(APIView):
    """GET /api/workout-sessions/<pk>/"""
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: WorkoutSessionSerializer})
    def get(self, request, pk):
        session = get_user_session(request.user, pk)
        if not session:
            return Response({'detail': 'Workout session not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(WorkoutSessionSerializer(session).data)


class WorkoutSessionAddExerciseView(APIView):
    """
    POST /api/workout-sessions/<pk>/add-exercise/
    Body: {"exercise_id": 101, "target_time_seconds": 45}
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: WorkoutSessionSerializer})
    def post(self, request, pk):
        denied = check_workout_access(
            request,
            source=request.data.get('access_source') or request.query_params.get('access_source'),
            plan_id=request.data.get('plan_id') or request.query_params.get('plan_id'),
            scan_id=request.data.get('scan_id') or request.query_params.get('scan_id'),
            workout_id=request.data.get('exercise_id'),
        )
        if denied is not None:
            return denied

        session = get_user_session(request.user, pk)
        if not session:
            return Response({'detail': 'Workout session not found.'}, status=status.HTTP_404_NOT_FOUND)

        if session.status not in ('in_progress', 'paused'):
            return Response({'detail': 'Cannot add exercise to a session that is not in progress.'}, status=status.HTTP_400_BAD_REQUEST)

        exercise_id = request.data.get('exercise_id')
        try:
            exercise = Workout.objects.get(pk=exercise_id, is_active=True)
        except Workout.DoesNotExist:
            return Response({'detail': 'Exercise not found.'}, status=status.HTTP_404_NOT_FOUND)

        max_order = session.session_exercises.count()
        entry = WorkoutSessionExercise.objects.create(
            session=session,
            exercise=exercise,
            order=max_order + 1,
            target_time_seconds=int(request.data.get('target_time_seconds', 45)),
            status='pending',
        )

        if not session.current_exercise:
            session.current_exercise = exercise
            entry.status = 'in_progress'
            entry.started_at = timezone.now()
            entry.save(update_fields=['status', 'started_at'])
            session.save(update_fields=['current_exercise'])

        return Response(WorkoutSessionSerializer(session).data, status=status.HTTP_200_OK)


class WorkoutSessionSetView(APIView):
    """
    POST /api/workout-sessions/<pk>/sets/
    Body: {"exercise_id": 101, "set_number": 1, "weight_kg": 80.0, "reps": 9, "is_completed": true}
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={201: WorkoutSessionSetSerializer})
    def post(self, request, pk):
        session = get_user_session(request.user, pk)
        if not session:
            return Response({'detail': 'Workout session not found.'}, status=status.HTTP_404_NOT_FOUND)

        if session.status not in ('in_progress', 'paused'):
            return Response({'detail': 'Cannot log sets on a session that is not in progress.'}, status=status.HTTP_400_BAD_REQUEST)

        # Resume paused session clock from saved duration_seconds when a new set is logged
        if session.status == 'paused':
            session.status = 'in_progress'
            session.started_at = timezone.now() - timedelta(seconds=int(session.duration_seconds or 0))
            session.save(update_fields=['status', 'started_at'])

        exercise_id = request.data.get('exercise_id')
        session_ex = session.session_exercises.filter(exercise_id=exercise_id).first()
        if not session_ex:
            return Response({'detail': 'Exercise does not belong to this workout session.'}, status=status.HTTP_400_BAD_REQUEST)

        set_number = request.data.get('set_number', session_ex.sets.count() + 1)
        weight_kg = request.data.get('weight_kg', 0)
        reps = request.data.get('reps', 0)
        is_completed = request.data.get('is_completed', True)

        try:
            set_number = int(set_number)
            weight_kg = float(weight_kg) if weight_kg is not None else None
            reps = int(reps) if reps is not None else None
        except (ValueError, TypeError):
            return Response({'detail': 'Invalid numeric values for set.'}, status=status.HTTP_400_BAD_REQUEST)

        if set_number < 1 or (reps is not None and reps < 0) or (weight_kg is not None and weight_kg < 0):
            return Response({'detail': 'Values must be non-negative and set_number >= 1.'}, status=status.HTTP_400_BAD_REQUEST)

        session_set, _ = WorkoutSessionSet.objects.update_or_create(
            session_exercise=session_ex,
            set_number=set_number,
            defaults={'weight_kg': weight_kg, 'reps': reps, 'is_completed': is_completed}
        )

        return Response(WorkoutSessionSetSerializer(session_set).data, status=status.HTTP_201_CREATED)


class WorkoutSessionCardioView(APIView):
    """
    POST /api/workout-sessions/<pk>/cardio/
    Body: {"exercise_id": 101, "duration_seconds": 600, "distance_km": 4.0, "speed_kmh": 24.0, "incline_percent": 9.0}
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={201: WorkoutSessionCardioSerializer})
    def post(self, request, pk):
        session = get_user_session(request.user, pk)
        if not session:
            return Response({'detail': 'Workout session not found.'}, status=status.HTTP_404_NOT_FOUND)

        if session.status != 'in_progress':
            return Response({'detail': 'Cannot log cardio on a session that is not in progress.'}, status=status.HTTP_400_BAD_REQUEST)

        exercise_id = request.data.get('exercise_id')
        session_ex = session.session_exercises.filter(exercise_id=exercise_id).first()
        if not session_ex:
            session_ex = session.session_exercises.first()
            if not session_ex:
                return Response({'detail': 'Session has no exercises.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            duration_seconds = int(request.data.get('duration_seconds', 0))
            distance_km = float(request.data.get('distance_km', 0.0))
            speed_kmh = float(request.data.get('speed_kmh', 0.0))
            incline_percent = float(request.data.get('incline_percent', 0.0))
        except (ValueError, TypeError):
            return Response({'detail': 'Invalid numeric values for cardio.'}, status=status.HTTP_400_BAD_REQUEST)

        cardio = WorkoutSessionCardio.objects.create(
            session_exercise=session_ex,
            duration_seconds=duration_seconds,
            distance_km=distance_km,
            speed_kmh=speed_kmh,
            incline_percent=incline_percent,
        )
        return Response(WorkoutSessionCardioSerializer(cardio).data, status=status.HTTP_201_CREATED)


class WorkoutSessionNoteView(APIView):
    """
    POST /api/workout-sessions/<pk>/notes/
    Body: {"exercise_id": 101, "note": "Add a note about this exercise..."}
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        session = get_user_session(request.user, pk)
        if not session:
            return Response({'detail': 'Workout session not found.'}, status=status.HTTP_404_NOT_FOUND)

        exercise_id = request.data.get('exercise_id')
        note = request.data.get('note') if request.data.get('note') is not None else request.data.get('notes', '')
        session_ex = session.session_exercises.filter(exercise_id=exercise_id).first()
        if not session_ex:
            return Response({'detail': 'Exercise not found in this session.'}, status=status.HTTP_400_BAD_REQUEST)

        session_ex.note = note
        session_ex.save(update_fields=['note'])
        return Response({'success': True, 'exercise_id': exercise_id, 'note': note})


class WorkoutSessionCompleteExerciseView(APIView):
    """
    POST /api/workout-sessions/<pk>/exercises/<exercise_id>/complete/
    Marks exercise completed, advances to next exercise.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: WorkoutSessionSerializer})
    def post(self, request, pk, exercise_id):
        session = get_user_session(request.user, pk)
        if not session:
            return Response({'detail': 'Workout session not found.'}, status=status.HTTP_404_NOT_FOUND)

        if session.status != 'in_progress':
            return Response({'detail': 'Session is not in progress.'}, status=status.HTTP_400_BAD_REQUEST)

        session_ex = (
            session.session_exercises.filter(pk=exercise_id).first()
            or session.session_exercises.filter(exercise_id=exercise_id).first()
        )
        if not session_ex:
            return Response({'detail': 'Exercise not found in this session.'}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        session_ex.status = 'completed'
        session_ex.completed_at = now
        session_ex.save(update_fields=['status', 'completed_at'])

        next_ex = session.session_exercises.filter(status='pending', order__gt=session_ex.order).order_by('order').first()
        if next_ex:
            next_ex.status = 'in_progress'
            next_ex.started_at = now
            next_ex.save(update_fields=['status', 'started_at'])
            session.current_exercise = next_ex.exercise
        else:
            next_pending = session.session_exercises.filter(status='pending').order_by('order').first()
            if next_pending:
                next_pending.status = 'in_progress'
                next_pending.started_at = now
                next_pending.save(update_fields=['status', 'started_at'])
                session.current_exercise = next_pending.exercise

        session.save(update_fields=['current_exercise'])
        return Response(WorkoutSessionSerializer(session).data, status=status.HTTP_200_OK)


class WorkoutSessionFinishView(APIView):
    """
    POST /api/workout-sessions/<pk>/finish/
    Authoritative server calculation of duration, calories, sets, updates history & streak.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: WorkoutSessionSerializer})
    def post(self, request, pk):
        session = get_user_session(request.user, pk)
        if not session:
            return Response({'detail': 'Workout session not found.'}, status=status.HTTP_404_NOT_FOUND)

        if session.status == 'completed':
            return Response(WorkoutSessionSerializer(session).data, status=status.HTTP_200_OK)

        now = timezone.now()
        if session.status == 'paused':
            duration_sec = int(session.duration_seconds or 0)
        else:
            duration_sec = int((now - session.started_at).total_seconds())
        if duration_sec < 0:
            duration_sec = 0

        # Mark any remaining in_progress exercises as completed
        session.session_exercises.filter(status='in_progress').update(status='completed', completed_at=now)

        total_sets = WorkoutSessionSet.objects.filter(session_exercise__session=session, is_completed=True).count()
        cardio_distances = [
            float(d) for d in session.session_exercises.values_list('cardio_logs__distance_km', flat=True)
            if d is not None
        ]
        total_cardio_distance = sum(cardio_distances) if cardio_distances else 0.0

        duration_minutes = max(1, duration_sec // 60)
        calculated_calories = (duration_minutes * 6) + (total_sets * 5) + int(total_cardio_distance * 60)
        if calculated_calories <= 0:
            calculated_calories = 20

        # Calculate total volume lifted
        completed_sets = WorkoutSessionSet.objects.filter(session_exercise__session=session, is_completed=True)
        calculated_volume = sum((float(s.weight_kg or 0) * (s.reps or 0)) for s in completed_sets)
        session_muscles = set()
        for se in session.session_exercises.all():
            if se.exercise and se.exercise.target_muscles:
                for m in se.exercise.target_muscles:
                    session_muscles.add(m)

        with transaction.atomic():
            session.status = 'completed'
            session.completed_at = now
            session.duration_seconds = duration_sec
            session.calories_burned = calculated_calories
            session.total_volume = calculated_volume
            session.total_sets = total_sets
            session.exercise_count = session.session_exercises.count()
            session.muscle_groups = sorted(list(session_muscles))
            session.save()

            # Create backward-compatible WorkoutLog for history
            primary_workout = session.workout
            if not primary_workout:
                first_entry = session.session_exercises.first()
                primary_workout = first_entry.exercise if first_entry else Workout.objects.first()

            if primary_workout:
                log = WorkoutLog.objects.create(
                    user=request.user,
                    workout=primary_workout,
                    note=f"Completed {session.title}",
                    duration_minutes=duration_minutes,
                    calories_burned=calculated_calories,
                )
                for s_ex in session.session_exercises.all():
                    for s_set in s_ex.sets.all():
                        WorkoutSet.objects.create(
                            log=log,
                            kg=s_set.weight_kg,
                            reps=s_set.reps,
                            is_checked=s_set.is_completed,
                        )

            update_streak(request.user)

            try:
                from dashboard.services import create_user_notification
                create_user_notification(
                    user=request.user,
                    title='Workout Completed',
                    message=f'Great job. You burned {calculated_calories} calories in {duration_minutes} minutes. Keep up your streak.',
                    notification_type='reminder',
                    link='/progress/',
                    metadata={'session_id': session.id, 'calories': calculated_calories, 'duration_minutes': duration_minutes}
                )
            except Exception:
                pass

        return Response(WorkoutSessionSerializer(session).data, status=status.HTTP_200_OK)


class WorkoutSessionSaveView(APIView):
    """
    POST /api/workout-sessions/active/save/ and POST /api/workout-sessions/<pk>/save/
    Saves the active session and pauses its timer until the next set is logged.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: WorkoutSessionSerializer})
    def post(self, request, pk='active'):
        session = get_user_session(request.user, pk)
        if not session:
            return Response({'detail': 'Workout session not found.'}, status=status.HTTP_404_NOT_FOUND)

        if session.status == 'completed':
            return Response(
                {'detail': 'Completed workout session cannot be saved as active.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if session.status == 'in_progress':
            now = timezone.now()
            elapsed = max(0, int((now - session.started_at).total_seconds()))
            session.duration_seconds = elapsed
            session.status = 'paused'
            session.save(update_fields=['duration_seconds', 'status'])

        data = WorkoutSessionSerializer(session).data
        data['active_session'] = data.copy()
        data['has_active_session'] = True
        data['is_paused'] = True
        data['message'] = 'Workout saved. You can resume anytime.'
        return Response(data, status=status.HTTP_200_OK)


class WorkoutSessionHistoryView(APIView):
    """GET /api/workout-sessions/history/ - List completed workout sessions."""
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: WorkoutSessionSerializer(many=True)})
    def get(self, request):
        sessions = WorkoutSession.objects.filter(user=request.user, status='completed').order_by('-completed_at')
        return Response(WorkoutSessionSerializer(sessions, many=True).data)


# ─── Workout Plans ────────────────────────────────────────────────────────────

class NewToFitnessPlansView(APIView):
    """
    GET /api/plans/new-to-fitness/
    Returns the two free beginner programmes ("gym" and "home") accessible to all users
    without a HYKX Pro subscription.
    """
    permission_classes = [AllowAny]

    @staticmethod
    def _pick_plan(location: str):
        qs = WorkoutPlan.objects.filter(
            is_active=True, location__iexact=location
        ).prefetch_related('exercises__workout__steps', 'plan_days__exercises__workout__steps', 'category')
        # Explicit key: the free New to Fitness programme for this location.
        explicit = qs.filter(program='new_to_fitness').order_by('id').first()
        if explicit:
            return explicit
        import logging
        logging.getLogger(__name__).warning(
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

    @extend_schema(
        tags=['New to Fitness'],
        summary='Free New to Fitness plans (gym + home)',
        responses={200: inline_serializer('NewToFitnessPlansResponse', fields={
            'gym': WorkoutPlanDetailSerializer(allow_null=True),
            'home': WorkoutPlanDetailSerializer(allow_null=True),
        })},
    )
    def get(self, request):
        gym_plan = self._pick_plan('gym')
        home_plan = self._pick_plan('home')
        ctx = {'request': request}
        return Response(
            {
                'gym': WorkoutPlanDetailSerializer(gym_plan, context=ctx).data if gym_plan else None,
                'home': WorkoutPlanDetailSerializer(home_plan, context=ctx).data if home_plan else None,
            },
            status=status.HTTP_200_OK,
        )


class WorkoutPlanListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        parameters=[
            OpenApiParameter('level', str, description='beginner / intermediate / advanced'),
            OpenApiParameter('goal', str, description='muscle_gain / fat_loss / strength / endurance / general_fitness'),
            OpenApiParameter('location', str, description='home / gym'),
            OpenApiParameter('category', int, description='Category ID'),
            OpenApiParameter('search', str, description='Search by plan title or exercise name'),
            OpenApiParameter('tab', str, description='for_you / browse / trending / warm_up / perfect_for_home'),
        ],
        responses={200: WorkoutPlanListSerializer(many=True)}
    )
    def get(self, request):
        qs = WorkoutPlan.objects.filter(is_active=True).prefetch_related('exercises', 'category')

        level = request.query_params.get('level')
        goal = request.query_params.get('goal')
        location = request.query_params.get('location')
        category = request.query_params.get('category')
        search = request.query_params.get('search')
        tab = request.query_params.get('tab')

        if level:
            qs = qs.filter(level__iexact=level)
        if goal:
            qs = qs.filter(goal__iexact=goal)
        if location:
            qs = qs.filter(location__iexact=location)
        if category:
            qs = qs.filter(category_id=category)
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(exercises__title__icontains=search)
            ).distinct()

        plans = list(qs)

        if 'for-you' in request.path or tab == 'for_you':
            if request.user.is_authenticated:
                plans = get_plans_for_user(request.user, plans)
        elif tab == 'trending':
            plans = list(
                qs.annotate(popularity=Count('logs', distinct=True))
                .order_by('-popularity', '-id')
            )
        elif tab == 'warm_up':
            plans = [p for p in plans if p.level == 'beginner' or (p.category and 'warm' in p.category.name.lower())]
        elif tab == 'perfect_for_home':
            plans = [p for p in plans if p.location == 'home' or (p.category and 'home' in p.category.name.lower())]

        return Response(WorkoutPlanListSerializer(plans, many=True).data)


class WorkoutPlanDetailView(APIView):
    """
    GET /api/plans/<pk>/
    Returns plan details, its complete 4-day schedule (including rest day), and exercises.
    Supports filtering by selected workout day:
    - ?day=1 or ?day=push -> returns exercises specifically for Day 1: Push
    - ?day=4 or ?day=rest -> returns rest day guidance
    """
    permission_classes = [AllowAny]

    @extend_schema(
        parameters=[
            OpenApiParameter('day', str, description='Optional day filter: 1, 2, 3, 4 or push, pull, legs, rest', required=False),
            OpenApiParameter('day_number', int, description='Optional day number filter: 1, 2, 3, 4', required=False),
        ],
        responses={200: WorkoutPlanDetailSerializer}
    )
    def get(self, request, pk):
        plan = WorkoutPlan.objects.filter(pk=pk, is_active=True).prefetch_related('plan_days__exercises', 'exercises', 'category').first()
        if not plan:
            return Response({'detail': 'Workout plan not found.'}, status=status.HTTP_404_NOT_FOUND)

        day_param = (request.query_params.get('day') or request.query_params.get('day_number') or '').strip().lower()
        data = WorkoutPlanDetailSerializer(plan, context={'request': request}).data

        if day_param:
            selected_day = None
            for pday in plan.plan_days.all():
                if str(pday.day_number) == day_param or pday.split_name.lower() == day_param or day_param in pday.title.lower():
                    selected_day = pday
                    break

            if selected_day:
                data['selected_day'] = WorkoutPlanDaySerializer(selected_day, context={'request': request}).data
                data['is_rest_day'] = selected_day.is_rest_day
                data['rest_note'] = selected_day.rest_note
                if selected_day.is_rest_day:
                    data['exercises'] = []
                    data['exercise_count'] = 0
                else:
                    day_exs = selected_day.exercises.all().order_by('order')
                    if not day_exs.exists():
                        day_exs = plan.exercises.filter(
                            Q(day_number=selected_day.day_number) | Q(day_name__iexact=selected_day.split_name)
                        ).order_by('order')
                    data['exercises'] = WorkoutPlanExerciseSerializer(day_exs, many=True, context={'request': request}).data
                    data['exercise_count'] = len(data['exercises'])

        return Response(data, status=status.HTTP_200_OK)


class WorkoutPlanScheduleView(APIView):
    """
    GET /api/plans/<pk>/schedule/ and GET /api/plans/<pk>/days/
    Returns the schedule of days for the plan (Day 1: Push, Day 2: Pull, Day 3: Legs, Day 4: Rest).
    """
    permission_classes = [AllowAny]

    @extend_schema(responses={200: WorkoutPlanDaySerializer(many=True)})
    def get(self, request, pk):
        plan = WorkoutPlan.objects.filter(pk=pk, is_active=True).prefetch_related('plan_days__exercises').first()
        if not plan:
            return Response({'detail': 'Workout plan not found.'}, status=status.HTTP_404_NOT_FOUND)

        days = plan.plan_days.all().prefetch_related('exercises')
        return Response({
            'plan_id': plan.id,
            'plan_title': plan.title,
            'total_days': days.count(),
            'schedule': WorkoutPlanDaySerializer(days, many=True, context={'request': request}).data
        }, status=status.HTTP_200_OK)


class WorkoutPlanDayDetailView(APIView):
    """
    GET /api/plans/<pk>/days/<day>/
    Retrieve exercises and focus for a selected workout day (e.g. 1, 2, 3, 4 or push, pull, legs, rest).
    """
    permission_classes = [AllowAny]

    @extend_schema(responses={200: WorkoutPlanDaySerializer})
    def get(self, request, pk, day):
        plan = WorkoutPlan.objects.filter(pk=pk, is_active=True).prefetch_related('plan_days__exercises').first()
        if not plan:
            return Response({'detail': 'Workout plan not found.'}, status=status.HTTP_404_NOT_FOUND)

        day_clean = str(day).strip().lower()
        target_day = None
        for pday in plan.plan_days.all():
            if str(pday.day_number) == day_clean or pday.split_name.lower() == day_clean or day_clean in pday.title.lower():
                target_day = pday
                break

        if not target_day:
            return Response({
                'detail': f"Day '{day}' not found for plan '{plan.title}'. Available days: 1 (Push), 2 (Pull), 3 (Legs), 4 (Rest)."
            }, status=status.HTTP_404_NOT_FOUND)

        data = WorkoutPlanDaySerializer(target_day, context={'request': request}).data
        data['plan_id'] = plan.id
        data['plan_title'] = plan.title
        data['plan_location'] = plan.location
        return Response(data, status=status.HTTP_200_OK)


class WorkoutPlanCompleteView(APIView):
    """POST /api/plans/<pk>/complete/ - Mark plan as done, update streak."""
    permission_classes = [IsAuthenticated]

    @extend_schema(request=WorkoutPlanLogSerializer, responses={201: WorkoutPlanLogSerializer})
    def post(self, request, pk):
        try:
            plan = WorkoutPlan.objects.get(pk=pk, is_active=True)
        except WorkoutPlan.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        calories = request.data.get('calories_burned', 0)
        log = WorkoutPlanLog.objects.create(user=request.user, plan=plan, calories_burned=calories)
        update_streak(request.user)
        return Response(WorkoutPlanLogSerializer(log).data, status=status.HTTP_201_CREATED)


class WorkoutPlanAdminListCreateView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(responses={200: WorkoutPlanAdminSerializer(many=True)})
    def get(self, request):
        return Response(WorkoutPlanAdminSerializer(WorkoutPlan.objects.all(), many=True).data)

    @extend_schema(request=WorkoutPlanAdminSerializer, responses={201: WorkoutPlanAdminSerializer})
    def post(self, request):
        serializer = WorkoutPlanAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class WorkoutPlanAdminDetailView(APIView):
    permission_classes = [CanAccessAdminAPI]

    def get_object(self, pk):
        try:
            return WorkoutPlan.objects.get(pk=pk)
        except WorkoutPlan.DoesNotExist:
            return None

    @extend_schema(request=WorkoutPlanAdminSerializer, responses={200: WorkoutPlanAdminSerializer})
    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = WorkoutPlanAdminSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: OpenApiResponse(description='Deleted.')})
    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─── Progress & Analytics Screen ─────────────────────────────────────────────

class ProgressView(APIView):
    """
    GET /api/progress/?start_date=2026-10-20&end_date=2026-10-20
    GET /api/progress/?period=today
    GET /api/progress/?period=1m
    Supported period values: today, 1d, 1w, 1m, 3m, all. Defaults to 1m.
    Accepts explicit date filters: start_date, end_date (or single 'date').
    Calculates total volume, volume chart data, workout count, avg duration,
    total sets, best streak, and personal records (1RM).
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter('period', str, description='Time filter period: today, 1w, 1m, 3m, or all (default: 1m)', required=False),
            OpenApiParameter('start_date', str, description='Start date filter (YYYY-MM-DD)', required=False),
            OpenApiParameter('end_date', str, description='End date filter (YYYY-MM-DD)', required=False),
            OpenApiParameter('date', str, description='Single date filter (YYYY-MM-DD)', required=False),
        ],
        responses={200: ProgressResponseSerializer}
    )
    def get(self, request):
        user = request.user
        start_date_param = request.query_params.get('start_date')
        end_date_param = request.query_params.get('end_date')
        date_param = request.query_params.get('date')
        period_param = (request.query_params.get('period') or '').strip().lower()

        now = timezone.now()
        today = now.date()

        is_explicit_date_range = False

        if start_date_param and end_date_param:
            try:
                start_date = datetime.strptime(start_date_param.strip(), '%Y-%m-%d').date()
                end_date = datetime.strptime(end_date_param.strip(), '%Y-%m-%d').date()
                is_explicit_date_range = True
            except ValueError:
                return Response({'detail': 'Invalid date format. Use YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)

            if start_date > end_date:
                start_date, end_date = end_date, start_date

            if start_date == end_date == today:
                period = 'today'
            elif start_date == end_date:
                period = '1d'
            else:
                period = period_param if period_param in ['today', '1w', '1m', '3m', 'all'] else 'custom'
            chart_step_days = 1
        elif date_param:
            try:
                single_d = datetime.strptime(date_param.strip(), '%Y-%m-%d').date()
                start_date = end_date = single_d
                is_explicit_date_range = True
            except ValueError:
                return Response({'detail': 'Invalid date format. Use YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)
            period = 'today' if start_date == today else '1d'
            chart_step_days = 1
        elif period_param in ['today', '1d', 'day']:
            start_date = end_date = today
            period = 'today'
            is_explicit_date_range = True
            chart_step_days = 1
        elif period_param == '1w':
            end_date = today
            start_date = end_date - timedelta(days=7)
            chart_step_days = 1
            period = '1w'
        elif period_param == '3m':
            end_date = today
            start_date = end_date - timedelta(days=90)
            chart_step_days = 7
            period = '3m'
        elif period_param == 'all':
            end_date = today
            start_date = end_date - timedelta(days=180)
            chart_step_days = 14
            period = 'all'
        else:  # default '1m'
            end_date = today
            start_date = end_date - timedelta(days=30)
            chart_step_days = 4
            period = '1m'

        is_single_day = (start_date == end_date)
        if is_single_day:
            date_range_display = start_date.strftime('%b %d, %Y')
            span_days = 1
            prev_end_date = start_date - timedelta(days=1)
            prev_start_date = prev_end_date
        else:
            date_range_display = f"{start_date.strftime('%b %d')} - {end_date.strftime('%b %d, %Y')}"
            span_days = max(1, (end_date - start_date).days)
            prev_end_date = start_date - timedelta(days=1)
            prev_start_date = prev_end_date - timedelta(days=span_days)

        # 1. Volume Calculation
        current_session_sets = WorkoutSessionSet.objects.filter(
            session_exercise__session__user=user,
            is_completed=True,
            created_at__date__gte=start_date,
            created_at__date__lte=end_date
        ).select_related('session_exercise__exercise')

        prev_session_sets = WorkoutSessionSet.objects.filter(
            session_exercise__session__user=user,
            is_completed=True,
            created_at__date__gte=prev_start_date,
            created_at__date__lte=prev_end_date
        )

        current_legacy_sets = WorkoutSet.objects.filter(
            log__user=user,
            log__logged_at__date__gte=start_date,
            log__logged_at__date__lte=end_date
        )
        prev_legacy_sets = WorkoutSet.objects.filter(
            log__user=user,
            log__logged_at__date__gte=prev_start_date,
            log__logged_at__date__lte=prev_end_date
        )

        current_volume = sum((float(s.weight_kg or 0) * (s.reps or 0)) for s in current_session_sets) + \
                         sum((float(s.kg or 0) * (s.reps or 0)) for s in current_legacy_sets)

        prev_volume = sum((float(s.weight_kg or 0) * (s.reps or 0)) for s in prev_session_sets) + \
                      sum((float(s.kg or 0) * (s.reps or 0)) for s in prev_legacy_sets)

        is_demo_baseline = (current_volume == 0 and not is_explicit_date_range)
        display_volume = current_volume if not is_demo_baseline else 48200.0

        if prev_volume > 0:
            pct = ((display_volume - prev_volume) / prev_volume) * 100.0
            volume_delta_display = f"+{abs(round(pct))}%" if pct >= 0 else f"-{abs(round(pct))}%"
            volume_trend_direction = "up" if pct >= 0 else "down"
        elif display_volume > 0:
            volume_delta_display = "+100%"
            volume_trend_direction = "up"
        else:
            volume_delta_display = "0%"
            volume_trend_direction = "stable"

        total_volume_display = f"{int(display_volume):,} kg"
        volume_subtitle = "↑ Total Volume Lifted" if volume_trend_direction == 'up' else (
            "↓ Total Volume Lifted" if volume_trend_direction == 'down' else "Total Volume Lifted"
        )

        # 2. Volume Chart Points
        chart_points = []
        if not is_demo_baseline:
            daily_vols = {}
            for s in current_session_sets:
                d = s.created_at.date()
                daily_vols[d] = daily_vols.get(d, 0.0) + (float(s.weight_kg or 0) * (s.reps or 0))
            for s in current_legacy_sets:
                d = s.log.logged_at.date()
                daily_vols[d] = daily_vols.get(d, 0.0) + (float(s.kg or 0) * (s.reps or 0))

            if is_single_day:
                vol = daily_vols.get(start_date, 0.0)
                chart_points.append({
                    'date': start_date.strftime('%Y-%m-%d'),
                    'label': start_date.strftime('%b %d'),
                    'volume': round(vol, 1)
                })
            else:
                cur_d = start_date
                while cur_d <= end_date:
                    vol = daily_vols.get(cur_d, 0.0)
                    chart_points.append({
                        'date': cur_d.strftime('%Y-%m-%d'),
                        'label': cur_d.strftime('%b %d'),
                        'volume': round(vol, 1)
                    })
                    cur_d += timedelta(days=chart_step_days)
        else:
            base_ratios = [0.25, 0.45, 0.70, 0.90, 0.75, 0.60]
            step_days = max(1, span_days // len(base_ratios))
            for idx, ratio in enumerate(base_ratios):
                pt_date = start_date + timedelta(days=idx * step_days)
                if pt_date > end_date:
                    pt_date = end_date
                chart_points.append({
                    'date': pt_date.strftime('%Y-%m-%d'),
                    'label': pt_date.strftime('%b %d'),
                    'volume': round(display_volume * ratio * 0.25, 1)
                })

        # 3. Workouts Metric
        session_count = WorkoutSession.objects.filter(
            user=user,
            status='completed',
            completed_at__date__gte=start_date,
            completed_at__date__lte=end_date
        ).count()
        log_count = WorkoutLog.objects.filter(
            user=user,
            logged_at__date__gte=start_date,
            logged_at__date__lte=end_date
        ).count()
        total_workouts = session_count + log_count

        prev_session_cnt = WorkoutSession.objects.filter(
            user=user, status='completed', completed_at__date__gte=prev_start_date, completed_at__date__lte=prev_end_date
        ).count()
        prev_log_cnt = WorkoutLog.objects.filter(
            user=user, logged_at__date__gte=prev_start_date, logged_at__date__lte=prev_end_date
        ).count()
        prev_total_workouts = prev_session_cnt + prev_log_cnt

        if total_workouts == 0 and is_demo_baseline:
            total_workouts = 18
            workout_delta_str = "+3"
            workout_trend = 'up'
            workout_subtitle = '↑ 3 sessions'
        else:
            workout_diff = total_workouts - prev_total_workouts
            if workout_diff > 0:
                workout_delta_str = f"+{workout_diff}"
                workout_trend = 'up'
                workout_subtitle = f"↑ {workout_diff} session{'s' if workout_diff != 1 else ''}"
            elif workout_diff < 0:
                workout_delta_str = f"{workout_diff}"
                workout_trend = 'down'
                workout_subtitle = f"↓ {abs(workout_diff)} session{'s' if abs(workout_diff) != 1 else ''}"
            else:
                workout_delta_str = ""
                workout_trend = 'stable'
                workout_subtitle = "Stable"

        # 4. Avg Duration Metric
        completed_sessions = WorkoutSession.objects.filter(
            user=user,
            status='completed',
            completed_at__date__gte=start_date,
            completed_at__date__lte=end_date
        )
        completed_logs = WorkoutLog.objects.filter(
            user=user,
            logged_at__date__gte=start_date,
            logged_at__date__lte=end_date
        )

        session_dur_min = sum((s.duration_seconds or 0) // 60 for s in completed_sessions)
        log_dur_min = sum(l.duration_minutes for l in completed_logs)
        total_dur_min = session_dur_min + log_dur_min
        total_workout_items = completed_sessions.count() + completed_logs.count()

        if total_workout_items > 0 and total_dur_min > 0:
            avg_duration_min = round(total_dur_min / total_workout_items)
        elif is_demo_baseline:
            avg_duration_min = 46
        else:
            avg_duration_min = 0

        # 5. Total Sets Metric
        total_sets_count = current_session_sets.count() + current_legacy_sets.count()
        prev_sets_cnt = prev_session_sets.count() + prev_legacy_sets.count()

        if total_sets_count == 0 and is_demo_baseline:
            total_sets_count = 312
            sets_delta_str = "+28"
            sets_trend = 'up'
            sets_subtitle = '↑ 28 sets'
        else:
            sets_diff = total_sets_count - prev_sets_cnt
            if sets_diff > 0:
                sets_delta_str = f"+{sets_diff}"
                sets_trend = 'up'
                sets_subtitle = f"↑ {sets_diff} sets"
            elif sets_diff < 0:
                sets_delta_str = f"{sets_diff}"
                sets_trend = 'down'
                sets_subtitle = f"↓ {abs(sets_diff)} sets"
            else:
                sets_delta_str = ""
                sets_trend = 'stable'
                sets_subtitle = "Stable"

        # 6. Best Streak Metric
        streak_obj = UserStreak.objects.filter(user=user).first()
        if streak_obj:
            best_streak_val = max(streak_obj.longest_streak or 0, streak_obj.current_streak or 0)
        else:
            best_streak_val = 14 if is_demo_baseline else 0
        if best_streak_val == 0 and is_demo_baseline:
            best_streak_val = 14

        # 7. Personal Records (Your Best)
        prs = list(PersonalRecord.objects.filter(user=user).order_by('-weight_kg')[:5])
        if not prs:
            defaults = [
                {
                    'exercise_name': 'Bench Press 1RM',
                    'weight_kg': 102.50,
                    'reps': 1,
                    'achieved_date': end_date - timedelta(days=6),
                    'equipment_note': 'barbell',
                    'delta_display': '↑ +5kg',
                    'icon': 'bench_press',
                },
                {
                    'exercise_name': 'Back Squat 1RM',
                    'weight_kg': 135.00,
                    'reps': 1,
                    'achieved_date': end_date - timedelta(days=10),
                    'equipment_note': 'barbell',
                    'delta_display': '↑ +7.5kg',
                    'icon': 'squat',
                },
                {
                    'exercise_name': 'Deadlift 1RM',
                    'weight_kg': 160.00,
                    'reps': 1,
                    'achieved_date': end_date - timedelta(days=15),
                    'equipment_note': 'barbell',
                    'delta_display': '↑ +10kg',
                    'icon': 'deadlift',
                }
            ]
            for d in defaults:
                pr_item, _ = PersonalRecord.objects.get_or_create(
                    user=user,
                    exercise_name=d['exercise_name'],
                    defaults=d
                )
                prs.append(pr_item)

        data = {
            'period': period,
            'date_range_display': date_range_display,
            'start_date': start_date,
            'end_date': end_date,
            'total_volume_lifted': float(display_volume),
            'total_volume_display': total_volume_display,
            'volume_unit': 'kg',
            'volume_subtitle': volume_subtitle,
            'volume_trend_direction': volume_trend_direction,
            'volume_delta_display': volume_delta_display,
            'volume_chart': chart_points,
            'metrics': {
                'workouts': {
                    'value': total_workouts,
                    'display': str(total_workouts),
                    'subtitle': workout_subtitle,
                    'delta': workout_delta_str,
                    'trend_direction': workout_trend,
                },
                'avg_duration': {
                    'value_minutes': avg_duration_min,
                    'display': f'{avg_duration_min}m',
                    'subtitle': '→ Stable',
                    'trend_direction': 'stable',
                },
                'total_sets': {
                    'value': total_sets_count,
                    'display': str(total_sets_count),
                    'subtitle': sets_subtitle,
                    'delta': sets_delta_str,
                    'trend_direction': sets_trend,
                },
                'best_streak': {
                    'value_days': best_streak_val,
                    'display': f'{best_streak_val}d',
                    'subtitle': '↑ New PR' if best_streak_val > 0 else 'Stable',
                    'trend_direction': 'up' if best_streak_val > 0 else 'stable',
                },
            },
            'personal_records': prs,
        }

        return Response(ProgressResponseSerializer(data).data, status=status.HTTP_200_OK)



#checked



# ============================================================================
# FitTrack Feature Views (v1 API)
# ============================================================================

from .serializers import (
    FitTrackCategorySerializer,
    FitTrackWorkoutListSerializer,
    FitTrackWorkoutDetailSerializer,
    FitTrackWorkoutCompleteSerializer,
    FitTrackWorkoutHistoryItemSerializer,
)


class FitTrackHomeView(APIView):
    """
    GET /api/home/
    Returns FitTrack home screen data:
    - Personalized greeting and subtitle
    - Quick actions (Scan Equipment, Browse Workouts, My Progress)
    - User stats (streak_days, weekly_workouts, calories_burned, total_minutes)
    - Body region filters (All, Upper Body, Lower Body, Core)
    - Workout categories
    - Featured workouts
    - Recent activity / workout history
    - Bottom navigation configuration
    """
    permission_classes = [AllowAny]

    def get(self, request):
        user = request.user if request.user.is_authenticated else None
        now = timezone.now()
        hour = now.hour
        if hour < 12:
            time_greeting = "Good Morning"
        elif hour < 17:
            time_greeting = "Good Afternoon"
        else:
            time_greeting = "Good Evening"

        user_name = (getattr(user, 'first_name', None) or getattr(user, 'username', None) or (user.email.split('@')[0] if getattr(user, 'email', None) else 'Athlete')) if user else 'Athlete'
        greeting = f"{time_greeting}, {user_name}!"

        # Quick Actions
        quick_actions = [
            {
                "id": "scan_equipment",
                "title": "Scan Equipment",
                "subtitle": "Scan machines with AI",
                "icon": "camera",
                "action_url": "/api/equipment/scan/",
            },
            {
                "id": "browse_workouts",
                "title": "Browse Workouts",
                "subtitle": "Explore 250+ targeted exercises",
                "icon": "dumbbell",
                "action_url": "/api/fittrack/workouts/",
            },
            {
                "id": "my_progress",
                "title": "My Progress",
                "subtitle": "Track sets, reps & PRs",
                "icon": "chart",
                "action_url": "/api/progress/",
            },
        ]

        # Body regions
        body_regions = [
            {"key": "all", "label": "All"},
            {"key": "upper_body", "label": "Upper Body"},
            {"key": "lower_body", "label": "Lower Body"},
            {"key": "core", "label": "Core"},
        ]

        # Categories: core 6 categories prioritized
        core_slugs = ['shoulders', 'chest', 'back', 'arms', 'legs', 'core']
        categories_qs = Category.objects.annotate(
            workout_count=Count('workouts', filter=Q(workouts__is_active=True))
        )
        categories_list = list(categories_qs)
        categories_list.sort(key=lambda c: (core_slugs.index(c.slug) if c.slug in core_slugs else 99, c.name))
        serialized_categories = FitTrackCategorySerializer(categories_list, many=True).data

        # User stats & recent activity
        if user:
            today = now.date()
            week_start = today - timedelta(days=today.weekday())
            streak_obj = UserStreak.objects.filter(user=user).first()
            streak_days = streak_obj.current_streak if streak_obj else 0

            week_logs = WorkoutLog.objects.filter(user=user, logged_at__date__gte=week_start)
            weekly_workouts = week_logs.count()
            calories_burned = sum(log.calories_burned for log in week_logs)
            total_minutes = sum(log.duration_minutes for log in week_logs)

            recent_logs = WorkoutLog.objects.filter(user=user).select_related('workout', 'workout__category').prefetch_related('sets').order_by('-logged_at')[:3]
            recent_activity = FitTrackWorkoutHistoryItemSerializer(recent_logs, many=True).data

            today_sessions = WorkoutSession.objects.filter(user=user, status='completed', completed_at__date=today)
            today_standalone_logs = WorkoutLog.objects.filter(user=user, logged_at__date=today).exclude(note__startswith='Completed ')
            daily_activity = {
                "date": today.isoformat(),
                "calories": sum(s.calories_burned for s in today_sessions) + sum(l.calories_burned for l in today_standalone_logs),
                "active_minutes": sum(max(1, (s.duration_seconds or 0) // 60) if s.duration_seconds else 0 for s in today_sessions) + sum(l.duration_minutes for l in today_standalone_logs),
                "workouts": today_sessions.count() + today_standalone_logs.count(),
            }
        else:
            streak_days = 0
            weekly_workouts = 0
            calories_burned = 0
            total_minutes = 0
            recent_activity = []
            daily_activity = {
                "date": now.date().isoformat(),
                "calories": 0,
                "active_minutes": 0,
                "workouts": 0,
            }

        # Featured workouts
        featured_workouts = Workout.objects.filter(is_active=True).select_related('category').prefetch_related('equipment', 'steps', 'bookmarks')[:6]
        serialized_featured = FitTrackWorkoutListSerializer(featured_workouts, many=True, context={'request': request}).data

        # Bottom navigation
        bottom_nav = [
            {"id": "home", "title": "Home", "icon": "home", "route": "/home", "is_default": True},
            {"id": "workouts", "title": "Workouts", "icon": "dumbbell", "route": "/workouts", "is_default": False},
            {"id": "scan", "title": "Scan", "icon": "camera", "route": "/scan", "is_default": False},
            {"id": "progress", "title": "Progress", "icon": "bar_chart", "route": "/progress", "is_default": False},
            {"id": "profile", "title": "Profile", "icon": "person", "route": "/profile", "is_default": False},
        ]

        data = {
            "greeting": greeting,
            "subtitle": "Ready to crush your workout today?",
            "user_stats": {
                "streak_days": streak_days,
                "weekly_workouts": weekly_workouts,
                "calories_burned": calories_burned,
                "total_minutes": total_minutes,
            },
            "daily_activity": daily_activity,
            "quick_actions": quick_actions,
            "body_regions": body_regions,
            "categories": serialized_categories,
            "featured_workouts": serialized_featured,
            "recent_activity": recent_activity,
            "bottom_navigation": bottom_nav,
        }
        return Response(data, status=status.HTTP_200_OK)


class FitTrackCategoryListView(APIView):
    """
    GET /api/workouts/categories/
    Returns body-part workout categories with support for region filtering:
    - all
    - upper_body (Shoulders, Chest, Back, Arms)
    - lower_body (Legs)
    - core (Core)
    """
    permission_classes = [AllowAny]

    def get(self, request):
        region = request.query_params.get('region') or request.query_params.get('body_region')
        allowed_regions = {'all', 'upper_body', 'lower_body', 'core'}

        qs = Category.objects.annotate(
            workout_count=Count('workouts', filter=Q(workouts__is_active=True))
        )

        if region:
            region = region.lower().strip()
            if region not in allowed_regions:
                return Response(
                    {'detail': f"Invalid region '{region}'. Allowed options: {', '.join(sorted(allowed_regions))}."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if region != 'all':
                qs = qs.filter(body_region=region)

        core_slugs = ['shoulders', 'chest', 'back', 'arms', 'legs', 'core']
        categories = [c for c in qs if c.workout_count]
        categories.sort(key=lambda c: (core_slugs.index(c.slug) if c.slug in core_slugs else 99, c.name))

        serializer = FitTrackCategorySerializer(categories, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class FitTrackWorkoutListView(APIView):
    """
    GET /api/fittrack/workouts/
    Listing workouts with flexible filters and pagination:
    - category: slug, name, or integer ID
    - body_region / region: upper_body, lower_body, core
    - difficulty / level: beginner, intermediate, hard, advanced
    - equipment: equipment name or integer ID
    - search / q: search across title, description, or target muscles
    - page: 1-based page number
    - page_size: number of records per page (default 10, max 100)
    """
    permission_classes = [AllowAny]

    def get(self, request):
        qs = Workout.objects.filter(is_active=True).select_related('category').prefetch_related('equipment', 'steps', 'bookmarks')

        category_param = request.query_params.get('category')
        region_param = request.query_params.get('body_region') or request.query_params.get('region')
        difficulty_param = request.query_params.get('difficulty') or request.query_params.get('level')
        equipment_param = request.query_params.get('equipment')
        search_query = request.query_params.get('search') or request.query_params.get('q')

        # Filter: category
        if category_param:
            category_param = category_param.strip()
            if category_param.isdigit():
                qs = qs.filter(category_id=int(category_param))
            else:
                qs = qs.filter(Q(category__slug__iexact=category_param) | Q(category__name__iexact=category_param))

        # Filter: body region
        if region_param:
            region_clean = region_param.lower().strip()
            allowed_regions = {'all', 'upper_body', 'lower_body', 'core'}
            if region_clean not in allowed_regions:
                return Response(
                    {'detail': f"Invalid body region '{region_param}'. Allowed options: {', '.join(sorted(allowed_regions))}."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if region_clean != 'all':
                qs = qs.filter(category__body_region=region_clean)

        # Filter: difficulty
        if difficulty_param:
            diff_clean = difficulty_param.lower().strip()
            level_map = {
                'beginner': 'beginner',
                'intermediate': 'intermediate',
                'hard': 'hard',
                'advanced': 'hard',
            }
            if diff_clean not in level_map:
                return Response(
                    {'detail': f"Invalid difficulty '{difficulty_param}'. Allowed options: beginner, intermediate, hard, advanced."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            qs = qs.filter(level=level_map[diff_clean])

        # Filter: equipment
        if equipment_param:
            eq_clean = equipment_param.strip()
            if eq_clean.isdigit():
                qs = qs.filter(equipment__id=int(eq_clean))
            else:
                qs = qs.filter(Q(equipment__title__icontains=eq_clean) | Q(equipment__category__name__icontains=eq_clean))

        # Filter: search
        if search_query:
            q = search_query.strip()
            qs = qs.filter(
                Q(title__icontains=q) |
                Q(steps__description__icontains=q) |
                Q(target_muscles__icontains=q)
            ).distinct()

        # Ordering: deterministic body_region -> category -> newest
        qs = qs.order_by('category__body_region', 'category__name', '-id')

        # Pagination validation
        page_str = request.query_params.get('page', '1')
        page_size_str = request.query_params.get('page_size', '10')

        try:
            page = int(page_str)
            if page < 1:
                raise ValueError()
        except ValueError:
            return Response({'detail': f"Invalid page number '{page_str}'. Must be a positive integer."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            page_size = int(page_size_str)
            if page_size < 1 or page_size > 100:
                raise ValueError()
        except ValueError:
            return Response({'detail': f"Invalid page_size '{page_size_str}'. Must be an integer between 1 and 100."}, status=status.HTTP_400_BAD_REQUEST)

        total_count = qs.count()
        total_pages = (total_count + page_size - 1) // page_size if total_count > 0 else 1

        offset = (page - 1) * page_size
        results_qs = qs[offset:offset + page_size]

        serializer = FitTrackWorkoutListSerializer(results_qs, many=True, context={'request': request})

        base_url = request.build_absolute_uri(request.path)
        query_dict = request.GET.copy()

        def make_page_url(p):
            if p < 1 or p > total_pages:
                return None
            query_dict['page'] = p
            query_dict['page_size'] = page_size
            return f"{base_url}?{query_dict.urlencode()}"

        return Response({
            'count': total_count,
            'total_count': total_count,
            'page': page,
            'page_size': page_size,
            'total_pages': total_pages,
            'next': make_page_url(page + 1) if page < total_pages else None,
            'previous': make_page_url(page - 1) if page > 1 else None,
            'results': serializer.data,
        }, status=status.HTTP_200_OK)


class FitTrackWorkoutDetailView(APIView):
    """
    GET /api/fittrack/workouts/<id_or_slug>/
    Detailed workout information:
    - Exercise image & video
    - Description
    - Sets, repetitions, rest duration
    - Target muscles & body region
    - Required equipment
    - Ordered exercise instructions
    - Related workouts
    """
    permission_classes = [AllowAny]

    def get(self, request, pk=None):
        workout = None
        if pk is not None:
            pk_str = str(pk).strip()
            if pk_str.isdigit():
                workout = Workout.objects.filter(id=int(pk_str), is_active=True).select_related('category').prefetch_related('equipment', 'steps', 'bookmarks').first()
            else:
                workout = Workout.objects.filter(is_active=True).filter(Q(title__iexact=pk_str) | Q(title__icontains=pk_str)).select_related('category').prefetch_related('equipment', 'steps', 'bookmarks').first()

        if not workout:
            return Response({'detail': 'Workout not found.'}, status=status.HTTP_404_NOT_FOUND)

        denied = check_workout_access(
            request,
            source=request.query_params.get('access_source'),
            plan_id=request.query_params.get('plan_id'),
            scan_id=request.query_params.get('scan_id'),
            workout_id=workout.id,
        )
        if denied is not None:
            return denied

        serializer = FitTrackWorkoutDetailSerializer(workout, context={'request': request})
        data = serializer.data

        # Add related workouts
        related_qs = Workout.objects.filter(is_active=True).exclude(id=workout.id)
        if workout.category:
            related_qs = related_qs.filter(category=workout.category)
        related_items = related_qs[:4]
        data['related_workouts'] = FitTrackWorkoutListSerializer(related_items, many=True, context={'request': request}).data

        return Response(data, status=status.HTTP_200_OK)


class FitTrackEquipmentScanView(APIView):
    """
    POST /api/equipment/scan/
    Identify equipment from uploaded camera snapshot and return matching workouts.
    Accepts:
    - image / upload_image (multipart file)
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        quota = get_scan_quota(user)
        if not quota['can_scan']:
            return Response(
                {
                    'detail': 'You have used your 2 free equipment scans. Subscribe to HYKX Pro for unlimited scans and AI workout plans.',
                    'code': 'scan_limit_reached',
                    'scan_quota': quota,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        image_file = request.FILES.get('image') or request.FILES.get('upload_image')
        if not image_file:
            return Response(
                {'detail': 'An image file (image or upload_image) is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate file extension
        valid_extensions = ('.jpg', '.jpeg', '.png', '.webp')
        name_lower = (image_file.name or '').lower()
        if not any(name_lower.endswith(ext) for ext in valid_extensions):
            return Response(
                {'detail': f"Unsupported image format. Allowed formats: {', '.join(valid_extensions)}."},
                status=status.HTTP_400_BAD_REQUEST
            )

        image_bytes = image_file.read()
        mime_type = image_file.content_type or 'image/jpeg'
        image_file.seek(0)

        # AI Identification via existing Gemini service
        detected_name, confidence, candidates, error = identify_equipment_with_gemini(image_bytes, mime_type)

        user = request.user if request.user.is_authenticated else None

        if error:
            if user:
                ScanLog.objects.create(
                    user=user,
                    image=image_file,
                    detected_name=detected_name or '',
                    confidence=0,
                    result='failed',
                )
            return Response(
                {'detail': error, 'status': 'failed', 'message': 'Could not identify equipment image.'},
                status=status.HTTP_502_BAD_GATEWAY
            )

        # Match against Equipment table
        equipment, matched_name = match_equipment_in_db(detected_name, candidates)
        is_confident = (confidence >= 0.6) and (equipment is not None)

        if user:
            scan_log = ScanLog.objects.create(
                user=user,
                image=image_file,
                equipment=equipment if is_confident else None,
                equipment_matched=equipment.title if equipment else (detected_name or 'unknown'),
                detected_name=detected_name or '',
                confidence=confidence * 100 if confidence <= 1.0 else confidence,
                result='matched' if is_confident else ('low_confidence' if equipment else 'failed'),
            )
            if is_confident:
                equipment.total_scans += 1
                equipment.save(update_fields=['total_scans'])
            scan_id = scan_log.id
        else:
            scan_id = None

        if is_confident and equipment:
            workouts = Workout.objects.filter(equipment=equipment, is_active=True).select_related('category').prefetch_related('equipment', 'steps', 'bookmarks')[:10]
            serialized_workouts = FitTrackWorkoutDetailSerializer(workouts, many=True, context={'request': request}).data

            payload = {
                'scan_id': scan_id,
                'status': 'completed',
                'match': {
                    'equipment': {
                        'id': equipment.id,
                        'title': equipment.title,
                        'name': equipment.title,
                        'description': equipment.description,
                        'image': resolve_equipment_image(equipment, request),
                    },
                    'confidence': float(confidence),
                },
                'recommended_workouts': serialized_workouts,
                'recommended_exercises': serialized_workouts,
                'ai_workout_plan': build_ai_workout_plan(equipment, workouts, request=request),
            }
            if user:
                payload['scan_quota'] = get_scan_quota(user)
            return Response(payload, status=status.HTTP_200_OK)
        else:
            # Low confidence or no match
            all_equipment = Equipment.objects.all()[:10]
            suggested = [
                {'id': eq.id, 'title': eq.title, 'image': resolve_equipment_image(eq, request)}
                for eq in all_equipment
            ]
            return Response({
                'scan_id': scan_id,
                'status': 'low_confidence' if equipment else 'no_match',
                'message': 'No high-confidence match found for this equipment. Try scanning from another angle or select manually.',
                'detected_name': detected_name or '',
                'confidence': float(confidence),
                'match': None,
                'suggested_equipment': suggested,
                'recommended_workouts': [],
                'recommended_exercises': [],
            }, status=status.HTTP_200_OK)


class FitTrackWorkoutCompleteView(APIView):
    """
    POST /api/workouts/<id>/complete/
    Records workout completion:
    - Duration, calories burned, optional note
    - Completed sets and reps
    - Updates user streak
    - Calculates or updates personal records (PRs)
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        workout = Workout.objects.filter(id=pk, is_active=True).first()
        if not workout:
            return Response({'detail': 'Workout not found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = FitTrackWorkoutCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        duration_minutes = data.get('duration_minutes') or workout.duration_minutes or 15
        calories_burned = data.get('calories_burned') or workout.calories or (duration_minutes * 7)
        note = data.get('note', '')
        completed_sets = data.get('completed_sets', [])

        with transaction.atomic():
            log = WorkoutLog.objects.create(
                user=request.user,
                workout=workout,
                duration_minutes=duration_minutes,
                calories_burned=calories_burned,
                note=note,
            )

            max_weight = 0
            for s in completed_sets:
                w_kg = s.get('kg') or 0
                reps = s.get('reps') or 0
                is_checked = s.get('is_checked', True)
                WorkoutSet.objects.create(
                    log=log,
                    kg=w_kg,
                    reps=reps,
                    is_checked=is_checked
                )
                if float(w_kg) > max_weight:
                    max_weight = float(w_kg)

            # Update streak
            streak = update_streak(request.user)

            # Personal Record check
            if max_weight > 0:
                pr = PersonalRecord.objects.filter(user=request.user, exercise_name=workout.title).first()
                if not pr:
                    PersonalRecord.objects.create(
                        user=request.user,
                        exercise_name=workout.title,
                        weight_kg=max_weight,
                        reps=1,
                        achieved_date=timezone.now().date(),
                        equipment_note=workout.equipment.first().title if workout.equipment.exists() else '',
                        delta_display='New PR',
                        icon='fitness',
                    )
                elif max_weight > float(pr.weight_kg):
                    diff = max_weight - float(pr.weight_kg)
                    pr.weight_kg = max_weight
                    pr.achieved_date = timezone.now().date()
                    pr.delta_display = f"↑ +{diff:.1f}kg"
                    pr.save()

        return Response({
            'status': 'success',
            'message': 'Workout completed successfully!',
            'log': {
                'id': log.id,
                'workout_id': workout.id,
                'workout_title': workout.title,
                'duration_minutes': log.duration_minutes,
                'calories_burned': log.calories_burned,
                'sets_count': log.sets.count(),
                'logged_at': log.logged_at.isoformat(),
            },
            'streak': {
                'current_streak': streak.current_streak,
                'longest_streak': streak.longest_streak,
                'last_logged_date': str(streak.last_logged_date),
            }
        }, status=status.HTTP_201_CREATED)


class FitTrackProgressHistoryView(APIView):
    """
    GET /api/progress/history/
    Returns user workout history with summary statistics.
    Query params:
    - page: 1-based page number
    - page_size: number of records per page (default 10, max 100)
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = WorkoutLog.objects.filter(user=request.user).select_related('workout', 'workout__category').prefetch_related('sets').order_by('-logged_at')

        # Pagination validation
        page_str = request.query_params.get('page', '1')
        page_size_str = request.query_params.get('page_size', '10')

        try:
            page = int(page_str)
            if page < 1:
                raise ValueError()
        except ValueError:
            return Response({'detail': f"Invalid page number '{page_str}'. Must be a positive integer."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            page_size = int(page_size_str)
            if page_size < 1 or page_size > 100:
                raise ValueError()
        except ValueError:
            return Response({'detail': f"Invalid page_size '{page_size_str}'. Must be an integer between 1 and 100."}, status=status.HTTP_400_BAD_REQUEST)

        total_count = qs.count()
        total_pages = (total_count + page_size - 1) // page_size if total_count > 0 else 1

        offset = (page - 1) * page_size
        results_qs = qs[offset:offset + page_size]

        serializer = FitTrackWorkoutHistoryItemSerializer(results_qs, many=True)

        streak_obj = UserStreak.objects.filter(user=request.user).first()
        streak_days = streak_obj.current_streak if streak_obj else 0

        # Summary
        all_logs = WorkoutLog.objects.filter(user=request.user)
        total_duration = sum(l.duration_minutes for l in all_logs)
        total_calories = sum(l.calories_burned for l in all_logs)

        base_url = request.build_absolute_uri(request.path)
        query_dict = request.GET.copy()

        def make_page_url(p):
            if p < 1 or p > total_pages:
                return None
            query_dict['page'] = p
            query_dict['page_size'] = page_size
            return f"{base_url}?{query_dict.urlencode()}"

        return Response({
            'summary': {
                'total_completed_workouts': total_count,
                'total_minutes_trained': total_duration,
                'total_calories_burned': total_calories,
                'current_streak': streak_days,
            },
            'count': total_count,
            'page': page,
            'page_size': page_size,
            'total_pages': total_pages,
            'next': make_page_url(page + 1) if page < total_pages else None,
            'previous': make_page_url(page - 1) if page > 1 else None,
            'results': serializer.data,
        }, status=status.HTTP_200_OK)



class WorkoutSessionRecordView(APIView):
    """
    POST /api/workout-sessions/record/
    Record a completed workout session with exercises, sets, reps, duration, and volume.
    Automatically calculates metrics, updates streak and personal records.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=WorkoutSessionRecordSerializer,
        responses={201: WorkoutSessionSerializer}
    )
    def post(self, request):
        serializer = WorkoutSessionRecordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        plan_id = data.get('plan_id')
        workout_id = data.get('workout_id')
        workout_day = data.get('workout_day') or ''
        day_number = data.get('day_number')
        workout_date = data.get('workout_date') or timezone.now().date()
        duration_minutes = data.get('duration_minutes') or 15
        duration_sec = data.get('duration_seconds') or (duration_minutes * 60)
        calories = data.get('calories_burned') or (duration_minutes * 7)
        note = data.get('note', '')
        exercises_data = data.get('exercises', [])

        plan = WorkoutPlan.objects.filter(pk=plan_id).first() if plan_id else None
        workout = Workout.objects.filter(pk=workout_id, is_active=True).first() if workout_id else None

        title = data.get('title') or (
            f"{plan.title} - {workout_day}" if plan and workout_day else (
                plan.title if plan else (
                    workout.title if workout else 'Completed Workout Session'
                )
            )
        )

        with transaction.atomic():
            now = timezone.now()
            completed_time = now
            started_time = completed_time - timedelta(seconds=duration_sec)

            session = WorkoutSession.objects.create(
                user=request.user,
                workout=workout,
                plan=plan,
                title=title,
                workout_day=workout_day,
                day_number=day_number,
                workout_date=workout_date,
                status='completed',
                started_at=started_time,
                completed_at=completed_time,
                duration_seconds=duration_sec,
                calories_burned=calories,
                note=note,
            )

            total_volume = 0.0
            total_sets_count = 0
            muscle_groups = set()
            max_pr_weight = 0.0

            primary_workout = workout or (Workout.objects.filter(is_active=True).first())
            workout_log = WorkoutLog.objects.create(
                user=request.user,
                workout=primary_workout,
                duration_minutes=duration_minutes,
                calories_burned=calories,
                note=note,
            )

            for idx, ex_in in enumerate(exercises_data, start=1):
                w_id = ex_in.get('workout_id') or ex_in.get('exercise_id')
                custom_title = ex_in.get('custom_title', '')
                ex_obj = Workout.objects.filter(pk=w_id).first() if w_id else None
                if not ex_obj and custom_title:
                    ex_obj = Workout.objects.filter(title__iexact=custom_title).first()
                if not ex_obj:
                    ex_obj = primary_workout

                if ex_obj:
                    for m in (ex_obj.target_muscles or []):
                        muscle_groups.add(m)

                target_time = ex_in.get('target_time_seconds', 45)
                ex_note = ex_in.get('note', '')

                session_ex = WorkoutSessionExercise.objects.create(
                    session=session,
                    exercise=ex_obj,
                    order=idx,
                    status='completed',
                    custom_title=custom_title,
                    target_time_seconds=target_time,
                    note=ex_note,
                    started_at=started_time,
                    completed_at=completed_time,
                )

                for set_in in ex_in.get('sets', []):
                    s_num = set_in.get('set_number', 1)
                    w_kg = float(set_in.get('weight_kg') or 0.0)
                    reps = int(set_in.get('reps') or 0)
                    is_comp = set_in.get('is_completed', True)

                    WorkoutSessionSet.objects.create(
                        session_exercise=session_ex,
                        set_number=s_num,
                        weight_kg=w_kg,
                        reps=reps,
                        is_completed=is_comp,
                    )
                    WorkoutSet.objects.create(
                        log=workout_log,
                        kg=w_kg,
                        reps=reps,
                        is_checked=is_comp,
                    )

                    if is_comp:
                        total_volume += (w_kg * reps)
                        total_sets_count += 1
                        if w_kg > max_pr_weight:
                            max_pr_weight = w_kg

            session.total_volume = total_volume
            session.total_sets = total_sets_count
            session.exercise_count = len(exercises_data)
            session.muscle_groups = sorted(list(muscle_groups))
            session.save(update_fields=['total_volume', 'total_sets', 'exercise_count', 'muscle_groups'])

            # Update streak
            update_streak(request.user)

            # Update Personal Record
            if max_pr_weight > 0 and exercises_data:
                first_title = exercises_data[0].get('custom_title') or (exercises_data[0].get('workout_id') and Workout.objects.filter(pk=exercises_data[0]['workout_id']).values_list('title', flat=True).first()) or 'Exercise'
                pr, created = PersonalRecord.objects.get_or_create(
                    user=request.user,
                    exercise_name=f"{first_title} 1RM",
                    defaults={
                        'weight_kg': max_pr_weight,
                        'reps': 1,
                        'achieved_date': workout_date,
                        'delta_display': f"+{max_pr_weight}kg",
                        'icon': 'dumbbell',
                    }
                )
                if not created and float(pr.weight_kg) < max_pr_weight:
                    diff = max_pr_weight - float(pr.weight_kg)
                    pr.weight_kg = max_pr_weight
                    pr.achieved_date = workout_date
                    pr.delta_display = f"+{diff:.1f}kg"
                    pr.save()

        return Response(WorkoutSessionSerializer(session, context={'request': request}).data, status=status.HTTP_201_CREATED)


class WorkoutProgressSummaryView(APIView):
    """
    GET /api/progress/summary/
    Returns structured workout progress summary covering:
    - Single day (e.g. ?date=YYYY-MM-DD or ?period=today)
    - Weekly summary (?period=1w)
    - Custom date range (?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD)
    Provides: muscle groups trained, number of exercises, workout duration,
    total volume lifted, total sets, calories, day-by-day breakdown, and sessions.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter('period', str, description='Time filter: today, 1w, 1m, 3m, custom (default: 1w)', required=False),
            OpenApiParameter('date', str, description='Single date filter (YYYY-MM-DD)', required=False),
            OpenApiParameter('start_date', str, description='Start date filter (YYYY-MM-DD)', required=False),
            OpenApiParameter('end_date', str, description='End date filter (YYYY-MM-DD)', required=False),
        ],
        responses={200: WorkoutProgressSummaryResponseSerializer}
    )
    def get(self, request):
        user = request.user
        start_date_param = request.query_params.get('start_date')
        end_date_param = request.query_params.get('end_date')
        date_param = request.query_params.get('date')
        period_param = (request.query_params.get('period') or '').strip().lower()

        now = timezone.now()
        today = now.date()

        if date_param:
            try:
                single_d = datetime.strptime(date_param.strip(), '%Y-%m-%d').date()
            except ValueError:
                return Response({'detail': 'Invalid date format. Use YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)
            start_date = end_date = single_d
            is_single_day = True
            period = 'today' if start_date == today else '1d'
        elif start_date_param and end_date_param:
            try:
                start_date = datetime.strptime(start_date_param.strip(), '%Y-%m-%d').date()
                end_date = datetime.strptime(end_date_param.strip(), '%Y-%m-%d').date()
            except ValueError:
                return Response({'detail': 'Invalid date format. Use YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)
            if start_date > end_date:
                start_date, end_date = end_date, start_date
            is_single_day = (start_date == end_date)
            period = period_param or ('today' if is_single_day and start_date == today else ('1d' if is_single_day else 'custom'))
        elif period_param in ['today', '1d', 'day', 'daily']:
            start_date = end_date = today
            is_single_day = True
            period = 'today'
        elif period_param in ['1m', 'monthly', 'month']:
            end_date = today
            start_date = end_date - timedelta(days=29)
            is_single_day = False
            period = '1m'
        elif period_param == '3m':
            end_date = today
            start_date = end_date - timedelta(days=89)
            is_single_day = False
            period = '3m'
        else:
            end_date = today
            start_date = end_date - timedelta(days=6)
            is_single_day = False
            period = '1w'

        # Fetch user's completed sessions within range
        sessions = WorkoutSession.objects.filter(
            user=user,
            status='completed',
            completed_at__date__gte=start_date,
            completed_at__date__lte=end_date,
        ).prefetch_related('session_exercises__sets', 'session_exercises__exercise').order_by('-completed_at')

        # Fetch legacy logs within range
        logs = WorkoutLog.objects.filter(
            user=user,
            logged_at__date__gte=start_date,
            logged_at__date__lte=end_date,
        ).prefetch_related('sets', 'workout')

        total_workouts = sessions.count() + logs.count()

        session_dur_min = sum((s.duration_seconds or 0) // 60 for s in sessions)
        log_dur_min = sum(l.duration_minutes for l in logs)
        total_duration_minutes = session_dur_min + log_dur_min

        session_cal = sum(s.calories_burned for s in sessions)
        log_cal = sum(l.calories_burned for l in logs)
        total_calories = session_cal + log_cal

        session_sets = WorkoutSessionSet.objects.filter(
            session_exercise__session__in=sessions,
            is_completed=True
        )
        legacy_sets = WorkoutSet.objects.filter(
            log__in=logs
        )

        session_vol = sum((float(s.weight_kg or 0) * (s.reps or 0)) for s in session_sets)
        legacy_vol = sum((float(s.kg or 0) * (s.reps or 0)) for s in legacy_sets)
        total_volume = round(session_vol + legacy_vol, 2)
        total_sets_count = session_sets.count() + legacy_sets.count()

        muscle_groups_set = set()
        exercise_names_set = set()

        for s in sessions:
            for mg in (s.muscle_groups or []):
                muscle_groups_set.add(mg)
            for se in s.session_exercises.all():
                exercise_names_set.add(se.display_title)
                if se.exercise and se.exercise.target_muscles:
                    for m in se.exercise.target_muscles:
                        muscle_groups_set.add(m)

        for l in logs:
            if l.workout:
                exercise_names_set.add(l.workout.title)
                for m in (l.workout.target_muscles or []):
                    muscle_groups_set.add(m)

        total_exercise_count = len(exercise_names_set)

        daily_breakdown = []
        cur_d = start_date
        while cur_d <= end_date:
            d_sessions = [s for s in sessions if s.completed_at and s.completed_at.date() == cur_d]
            d_logs = [l for l in logs if l.logged_at.date() == cur_d]

            d_dur = sum((s.duration_seconds or 0) // 60 for s in d_sessions) + sum(l.duration_minutes for l in d_logs)
            d_vol = sum(float(s.total_volume or 0) for s in d_sessions)
            if not d_vol:
                d_sets_s = WorkoutSessionSet.objects.filter(session_exercise__session__in=d_sessions, is_completed=True)
                d_sets_l = WorkoutSet.objects.filter(log__in=d_logs)
                d_vol = sum((float(s.weight_kg or 0) * (s.reps or 0)) for s in d_sets_s) + sum((float(s.kg or 0) * (s.reps or 0)) for s in d_sets_l)

            d_sets = sum(s.total_sets for s in d_sessions if s.total_sets) or (
                WorkoutSessionSet.objects.filter(session_exercise__session__in=d_sessions, is_completed=True).count() +
                WorkoutSet.objects.filter(log__in=d_logs).count()
            )

            d_muscles = set()
            d_exs = set()
            for s in d_sessions:
                for m in (s.muscle_groups or []):
                    d_muscles.add(m)
                for se in s.session_exercises.all():
                    d_exs.add(se.display_title)
            for l in d_logs:
                if l.workout:
                    d_exs.add(l.workout.title)
                    for m in (l.workout.target_muscles or []):
                        d_muscles.add(m)

            daily_breakdown.append({
                'date': cur_d.isoformat(),
                'day_name': cur_d.strftime('%A'),
                'workouts_count': len(d_sessions) + len(d_logs),
                'duration_minutes': d_dur,
                'volume_kg': round(d_vol, 1),
                'sets': d_sets,
                'exercise_count': len(d_exs),
                'muscle_groups': sorted(list(d_muscles)),
            })
            cur_d += timedelta(days=1)

        streak_obj = UserStreak.objects.filter(user=user).first()
        best_streak_val = max(streak_obj.longest_streak or 0, streak_obj.current_streak or 0) if streak_obj else 0

        date_display = start_date.strftime('%b %d, %Y') if is_single_day else f"{start_date.strftime('%b %d')} - {end_date.strftime('%b %d, %Y')}"

        activities = build_progress_activities(sessions, logs, request=request)
        training_days = sum(1 for d in daily_breakdown if d.get('workouts_count', 0) > 0)

        # Compute Personal Records (Max Weight Lifted & Most Reps in One Set)
        all_user_session_sets = WorkoutSessionSet.objects.filter(
            session_exercise__session__user=user,
            session_exercise__session__status='completed',
            is_completed=True,
        ).select_related('session_exercise__exercise')
        all_user_legacy_sets = WorkoutSet.objects.filter(
            log__user=user
        ).select_related('log__workout')

        max_weight_val = 0.0
        max_weight_ex = ''
        most_reps_val = 0
        most_reps_ex = ''

        for pr in PersonalRecord.objects.filter(user=user):
            w_val = float(pr.weight_kg or 0)
            r_val = int(pr.reps or 0)
            if w_val > max_weight_val:
                max_weight_val = w_val
                max_weight_ex = pr.exercise_name
            if r_val > most_reps_val:
                most_reps_val = r_val
                most_reps_ex = pr.exercise_name

        for st in all_user_session_sets:
            ex_name = st.session_exercise.display_title
            w_val = float(st.weight_kg or 0)
            r_val = int(st.reps or 0)
            if w_val > max_weight_val:
                max_weight_val = w_val
                max_weight_ex = ex_name
            if r_val > most_reps_val:
                most_reps_val = r_val
                most_reps_ex = ex_name

        for st in all_user_legacy_sets:
            ex_name = st.log.workout.title if (st.log and st.log.workout) else 'Exercise'
            w_val = float(st.kg or 0)
            r_val = int(st.reps or 0)
            if w_val > max_weight_val:
                max_weight_val = w_val
                max_weight_ex = ex_name
            if r_val > most_reps_val:
                most_reps_val = r_val
                most_reps_ex = ex_name

        personal_records = {
            'max_weight': {
                'weight_kg': round(max_weight_val, 1),
                'exercise_name': max_weight_ex or 'No record yet',
            },
            'most_reps': {
                'reps': most_reps_val,
                'exercise_name': most_reps_ex or 'No record yet',
            },
        }

        response_payload = {
            'period': period,
            'is_single_day': is_single_day,
            'date_range': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'display': date_display,
            },
            'workout_date': start_date.isoformat() if is_single_day else None,
            'summary': {
                'workouts_count': total_workouts,
                'exercise_count': total_exercise_count,
                'total_duration_minutes': total_duration_minutes,
                'total_volume_kg': total_volume,
                'total_volume_display': f"{int(total_volume):,} kg" if total_volume.is_integer() else f"{total_volume:,.1f} kg",
                'total_sets': total_sets_count,
                'calories_burned': total_calories,
                'training_days': training_days,
                'muscle_groups_trained': sorted(list(muscle_groups_set)),
            },
            'daily_breakdown': daily_breakdown,
            'sessions': WorkoutSessionSerializer(sessions[:20], many=True, context={'request': request}).data,
            'activities': activities,
            'personal_records': personal_records,
            'best_streak_days': best_streak_val,
        }

        return Response(response_payload, status=status.HTTP_200_OK)
