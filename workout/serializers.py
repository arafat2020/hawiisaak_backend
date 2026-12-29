from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import (
    Category, Equipment, Workout, WorkoutStep,
    WorkoutBookmark, WorkoutLog, WorkoutSet, CardioLog, UserStreak,
    WorkoutPlan, WorkoutPlanDay, WorkoutPlanExercise, WorkoutPlanLog,
    EducationalContent, WorkoutSession, WorkoutSessionExercise,
    WorkoutSessionSet, WorkoutSessionCardio, PersonalRecord,
)


from .image_catalog import (
    pick_category_network_image,
    pick_equipment_network_image,
    pick_plan_network_image,
    pick_workout_network_image,
)


class CategorySerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'body_region', 'icon', 'image', 'created_at']
        read_only_fields = ['id', 'created_at']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_category_image(obj, self.context.get('request'))



# ─── Image Resolution Helpers for Equipment & Workouts ───────────────────────

EQUIPMENT_IMAGE_FALLBACKS = {
    'barbell': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484797/equipment/barbell.png',
    'dumbbell': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484828/equipment/dumbbell.png',
    'dumble': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484828/equipment/dumbbell.png',
    'cable': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484829/equipment/cable_machine.png',
    'chest press': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484830/equipment/chest_press.png',
    'lat pull': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484830/equipment/lat_pulldown_machine.png',
    'pulldown': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484830/equipment/lat_pulldown_machine.png',
    'leg extension': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484831/equipment/leg_extension.png',
    'leg press': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484832/equipment/leg_press.png',
    'pull up': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484833/equipment/rear_pull_up.png',
    'pull-up': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484833/equipment/rear_pull_up.png',
    'reverse grip': 'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484833/equipment/reverse_grip_lat.png',
}

WORKOUT_BANNER_FALLBACKS = [
    'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484834/workouts/banner1.png',
    'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484835/workouts/banner2.jpg',
    'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484836/workouts/banner3.jpg',
    'https://res.cloudinary.com/dnu0axtez/image/upload/v1792484837/workouts/banner4.jpg',
]


def resolve_equipment_image(obj, request=None):
    if not obj:
        return None
    image_field = getattr(obj, 'image', None)
    if image_field:
        try:
            url = image_field.url
            if url and (url.startswith('http') or url.startswith('/')):
                if request and url.startswith('/'):
                    return request.build_absolute_uri(url)
                return url
        except Exception:
            val = str(image_field)
            if val and (val.startswith('http') or val.startswith('/')):
                if request and val.startswith('/'):
                    return request.build_absolute_uri(val)
                return val

    direct_url = (getattr(obj, 'image_url', None) or '').strip()
    if direct_url:
        if request and direct_url.startswith('/'):
            return request.build_absolute_uri(direct_url)
        return direct_url

    title_lower = (getattr(obj, 'title', None) or '').lower()
    for key, cdn_url in EQUIPMENT_IMAGE_FALLBACKS.items():
        if key in title_lower:
            return cdn_url

    return pick_equipment_network_image(getattr(obj, 'title', '') or '')


def resolve_workout_image(obj, request=None):
    if not obj:
        return None
    image_field = getattr(obj, 'image', None)
    if image_field:
        try:
            url = image_field.url
            if url and (url.startswith('http') or url.startswith('/')):
                if request and url.startswith('/'):
                    return request.build_absolute_uri(url)
                return url
        except Exception:
            val = str(image_field)
            if val and (val.startswith('http') or val.startswith('/')):
                if request and val.startswith('/'):
                    return request.build_absolute_uri(val)
                return val

    direct_url = (getattr(obj, 'image_url', None) or '').strip()
    if direct_url:
        if request and direct_url.startswith('/'):
            return request.build_absolute_uri(direct_url)
        return direct_url

    title = getattr(obj, 'title', '') or ''
    cat = getattr(obj, 'category', None)
    body_region = getattr(cat, 'body_region', '') if cat else ''
    muscles = ' '.join(getattr(obj, 'target_muscles', None) or [])
    return pick_workout_network_image(title=title, muscle_group=muscles, body_region=body_region)


def resolve_workout_videos(obj, request=None):
    """All available mp4 qualities for a workout: {'480': url|None, '1080': url|None, '4k': url|None}."""
    def absolute(url):
        url = (url or '').strip()
        if url and request and url.startswith('/'):
            return request.build_absolute_uri(url)
        return url or None
    return {
        '480': absolute(getattr(obj, 'video_url_480', '')),
        '1080': absolute(getattr(obj, 'video_url_hd', '')),
        '4k': absolute(getattr(obj, 'video_url_4k', '')),
    }


VIDEOS_SCHEMA = extend_schema_field({
    'type': 'object', 'nullable': True,
    'properties': {q: {'type': 'string', 'nullable': True} for q in ('480', '1080', '4k')},
})


def resolve_workout_video(obj, request=None):
    if not obj:
        return None
    video_field = getattr(obj, 'video', None)
    if video_field:
        try:
            url = video_field.url
            if url and (url.startswith('http') or url.startswith('/')):
                if request and url.startswith('/'):
                    return request.build_absolute_uri(url)
                return url
        except Exception:
            val = str(video_field)
            if val and (val.startswith('http') or val.startswith('/')):
                if request and val.startswith('/'):
                    return request.build_absolute_uri(val)
                return val

    direct_url = (getattr(obj, 'video_url', None) or '').strip()
    if direct_url:
        if request and direct_url.startswith('/'):
            return request.build_absolute_uri(direct_url)
        return direct_url
    return None


def resolve_plan_image(obj, request=None):
    if not obj:
        return None
    image_field = getattr(obj, 'image', None)
    if image_field:
        try:
            url = image_field.url
            if url and (url.startswith('http') or url.startswith('/')):
                if request and url.startswith('/'):
                    return request.build_absolute_uri(url)
                return url
        except Exception:
            pass

    direct_url = (getattr(obj, 'image_url', None) or '').strip()
    if direct_url:
        if request and direct_url.startswith('/'):
            return request.build_absolute_uri(direct_url)
        return direct_url

    return pick_plan_network_image(
        title=getattr(obj, 'title', '') or '',
        location=getattr(obj, 'location', 'gym') or 'gym',
    )


def resolve_category_image(obj, request=None):
    if not obj:
        return None
    image_field = getattr(obj, 'image', None)
    if image_field:
        try:
            url = image_field.url
            if url and (url.startswith('http') or url.startswith('/')):
                if request and url.startswith('/'):
                    return request.build_absolute_uri(url)
                return url
        except Exception:
            pass

    direct_url = (getattr(obj, 'image_url', None) or '').strip()
    if direct_url:
        if request and direct_url.startswith('/'):
            return request.build_absolute_uri(direct_url)
        return direct_url

    return pick_category_network_image(
        name=getattr(obj, 'name', '') or '',
        body_region=getattr(obj, 'body_region', '') or '',
    )


class EquipmentSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    image_upload = serializers.ImageField(write_only=True, required=False)
    linked_exercises = serializers.SerializerMethodField()
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)
    recommended_exercises = serializers.SerializerMethodField()

    class Meta:
        model = Equipment
        fields = [
            'id', 'category', 'category_name', 'title', 'description',
            'image', 'image_upload', 'linked_exercises', 'recommended_exercises',
            'total_scans', 'match_accuracy', 'created_at'
        ]
        read_only_fields = ['id', 'linked_exercises', 'total_scans', 'match_accuracy', 'created_at']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_equipment_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.IntegerField())
    def get_linked_exercises(self, obj):
        return obj.workouts.filter(is_active=True).count()

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_recommended_exercises(self, obj):
        workouts = obj.workouts.filter(is_active=True)[:10]
        return [
            {
                'id': w.id,
                'title': w.title,
                'name': w.title,
                'description': w.description or (w.steps.first().description if w.steps.exists() else ''),
                'image': w.image.url if w.image else None,
                'level': w.level,
                'duration_minutes': w.duration_minutes,
            }
            for w in workouts
        ]

    def create(self, validated_data):
        image = validated_data.pop('image_upload', None)
        instance = Equipment.objects.create(**validated_data)
        if image:
            instance.image = image
            instance.save()
        return instance

    def update(self, instance, validated_data):
        image = validated_data.pop('image_upload', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if image:
            instance.image = image
        instance.save()
        return instance


class WorkoutStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkoutStep
        fields = ['id', 'order', 'description']


class WorkoutListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views (user side)."""
    image = serializers.SerializerMethodField()
    is_bookmarked = serializers.SerializerMethodField()
    equipment_names = serializers.SerializerMethodField()
    body_region = serializers.SerializerMethodField()
    short_description = serializers.CharField(source='description', read_only=True)
    description = serializers.CharField(read_only=True)

    class Meta:
        model = Workout
        fields = [
            'id', 'title', 'image', 'duration_minutes', 'level', 'flag',
            'sets', 'reps', 'rest', 'target_muscles', 'body_region',
            'description', 'short_description', 'is_bookmarked', 'equipment_names',
        ]

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_body_region(self, obj):
        return obj.category.body_region if obj.category else None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_workout_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.BooleanField())
    def get_is_bookmarked(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.bookmarks.filter(user=request.user).exists()
        return False

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_equipment_names(self, obj):
        return list(obj.equipment.values_list('title', flat=True))


def determine_log_type(workout=None, custom_title='', target_time_seconds=0):
    title = (custom_title or (workout.title if workout else '')).lower()
    cat = (workout.category.name if (workout and workout.category) else '').lower()

    if 'cardio' in cat or any(w in title for w in ['treadmill', 'running', 'bike', 'cycle', 'cycling', 'rowing', 'rower', 'elliptical']):
        return 'cardio'
    if any(w in title for w in ['plank', 'hold', 'stretch']) or (target_time_seconds and target_time_seconds > 0 and 'body' in cat):
        return 'duration'
    if 'body' in cat or (workout and workout.flag == 'home' and not workout.equipment.exists()):
        return 'bodyweight'
    return 'strength'


class WorkoutDetailSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='title', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)
    log_type = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    video = serializers.SerializerMethodField()
    videos = serializers.SerializerMethodField()
    steps = WorkoutStepSerializer(many=True, read_only=True)
    instructions = serializers.SerializerMethodField()
    is_bookmarked = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    difficulty = serializers.CharField(source='level', read_only=True)
    exercise_type = serializers.CharField(source='flag', read_only=True)
    tags = serializers.ListField(source='target_muscles', child=serializers.CharField())
    muscles = serializers.SerializerMethodField()
    equipment_details = serializers.SerializerMethodField()
    recommendation = serializers.SerializerMethodField()

    class Meta:
        model = Workout
        fields = [
            'id', 'title', 'name', 'log_type', 'category_name', 'image', 'video', 'description', 'tags',
            'muscles', 'difficulty', 'exercise_type', 'sets', 'reps', 'rest',
            'level', 'flag', 'duration_minutes', 'steps', 'instructions',
            'equipment_details', 'recommendation', 'is_bookmarked',
            'hykx_section', 'video_hd', 'videos', 'attribution', 'external_id', 'source',
        ]

    video_hd = serializers.SerializerMethodField()

    @VIDEOS_SCHEMA
    def get_videos(self, obj):
        return resolve_workout_videos(obj, self.context.get('request'))

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_video_hd(self, obj):
        url = (obj.video_url_hd or '').strip()
        request = self.context.get('request')
        if url and request and url.startswith('/'):
            return request.build_absolute_uri(url)
        return url or None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_workout_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_video(self, obj):
        return resolve_workout_video(obj, self.context.get('request'))

    @extend_schema_field(serializers.CharField())
    def get_description(self, obj):
        if obj.exercise_description:
            return obj.exercise_description
        first_step = obj.steps.first()
        if first_step and first_step.description:
            return first_step.description
        cat = obj.category.name if obj.category else ''
        eq = obj.equipment.first()
        eq_name = eq.title if eq else ''
        parts = [p for p in [eq_name, cat] if p]
        return ' . '.join(parts)

    @extend_schema_field(serializers.BooleanField())
    def get_is_bookmarked(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.bookmarks.filter(user=request.user).exists()
        return False

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_instructions(self, obj):
        return list(obj.steps.values_list('description', flat=True))

    @extend_schema_field(serializers.DictField())
    def get_muscles(self, obj):
        target = obj.target_muscles or []
        return {
            'primary': target[0] if len(target) > 0 else '',
            'secondary': target[1:] if len(target) > 1 else [],
        }

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_equipment_details(self, obj):
        return [
            {
                'id': eq.id,
                'title': eq.title,
                'name': eq.title,
                'image': resolve_equipment_image(eq, self.context.get('request')),
            }
            for eq in obj.equipment.all()
        ]

    @extend_schema_field(serializers.DictField())
    def get_recommendation(self, obj):
        rest_sec = 60
        if obj.rest:
            digits = ''.join(c for c in obj.rest.split('-')[0] if c.isdigit())
            if digits:
                rest_sec = int(digits)
        sets_val = 3
        if obj.sets:
            s_digits = ''.join(c for c in obj.sets.split('-')[0] if c.isdigit())
            if s_digits:
                sets_val = int(s_digits)
        return {
            'sets': sets_val,
            'reps': obj.reps or '6-12',
            'rest_seconds': rest_sec,
        }

    @extend_schema_field(serializers.CharField())
    def get_log_type(self, obj):
        return determine_log_type(workout=obj)


class WorkoutAdminSerializer(serializers.ModelSerializer):
    """Full serializer for admin create/update."""
    image = serializers.SerializerMethodField()
    image_upload = serializers.ImageField(write_only=True, required=False)
    video_upload = serializers.FileField(write_only=True, required=False)
    video = serializers.SerializerMethodField()
    steps = WorkoutStepSerializer(many=True, read_only=True)
    steps_json = serializers.JSONField(write_only=True, required=False)
    equipment_json = serializers.JSONField(write_only=True, required=False)

    class Meta:
        model = Workout
        fields = [
            'id', 'title', 'image', 'image_upload', 'video', 'video_upload',
            'duration_minutes', 'level', 'flag',
            'sets', 'reps', 'rest', 'target_muscles',
            'equipment', 'equipment_json', 'category', 'steps', 'steps_json', 'is_active', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_plan_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_video(self, obj):
        return resolve_workout_video(obj, self.context.get('request'))

    def validate_equipment_json(self, value):
        if not isinstance(value, list) or any(not isinstance(item, int) for item in value):
            raise serializers.ValidationError('Expected a list of equipment IDs.')
        if Equipment.objects.filter(id__in=value).count() != len(set(value)):
            raise serializers.ValidationError('One or more equipment IDs are invalid.')
        return value

    def validate_steps_json(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError('Expected a list of workout steps.')
        return value

    def create(self, validated_data):
        image = validated_data.pop('image_upload', None)
        video = validated_data.pop('video_upload', None)
        equipment = validated_data.pop('equipment', [])
        equipment_ids = validated_data.pop('equipment_json', None)
        steps_data = validated_data.pop('steps_json', [])
        instance = Workout.objects.create(**validated_data)
        if image:
            instance.image = image
        if video:
            instance.video = video
        if image or video:
            instance.save()
        if equipment_ids is not None:
            instance.equipment.set(equipment_ids)
        elif equipment:
            instance.equipment.set(equipment)
        self._replace_steps(instance, steps_data)
        return instance

    def update(self, instance, validated_data):
        image = validated_data.pop('image_upload', None)
        video = validated_data.pop('video_upload', None)
        equipment = validated_data.pop('equipment', None)
        equipment_ids = validated_data.pop('equipment_json', None)
        steps_data = validated_data.pop('steps_json', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if image:
            instance.image = image
        if video:
            instance.video = video
        instance.save()
        if equipment_ids is not None:
            instance.equipment.set(equipment_ids)
        elif equipment is not None:
            instance.equipment.set(equipment)
        if steps_data is not None:
            self._replace_steps(instance, steps_data)
        return instance

    def _replace_steps(self, instance, steps_data):
        normalized = []
        for index, step in enumerate(steps_data, start=1):
            description = step.get('description', '') if isinstance(step, dict) else str(step)
            description = description.strip()
            if description:
                normalized.append(WorkoutStep(workout=instance, order=index, description=description))
        instance.steps.all().delete()
        WorkoutStep.objects.bulk_create(normalized)


# ─── Logging ──────────────────────────────────────────────────────────────────

class WorkoutSetSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkoutSet
        fields = ['id', 'kg', 'reps', 'is_checked']


class WorkoutLogSerializer(serializers.ModelSerializer):
    sets = WorkoutSetSerializer(many=True)

    class Meta:
        model = WorkoutLog
        fields = ['id', 'workout', 'note', 'duration_minutes', 'calories_burned', 'sets', 'logged_at']
        read_only_fields = ['id', 'logged_at']

    def create(self, validated_data):
        sets_data = validated_data.pop('sets', [])
        log = WorkoutLog.objects.create(**validated_data)
        for s in sets_data:
            WorkoutSet.objects.create(log=log, **s)
        return log

    def update(self, instance, validated_data):
        sets_data = validated_data.pop('sets', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if sets_data is not None:
            instance.sets.all().delete()
            for s in sets_data:
                WorkoutSet.objects.create(log=instance, **s)
        return instance


class CardioLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = CardioLog
        fields = ['id', 'workout', 'note', 'time_minutes', 'distance_km', 'speed_kmh', 'incline', 'logged_at']
        read_only_fields = ['id', 'logged_at']


# ─── Workout Plan ─────────────────────────────────────────────────────────────

class WorkoutPlanExerciseSerializer(serializers.ModelSerializer):
    time_display = serializers.SerializerMethodField()
    workout_id = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    instructions = serializers.SerializerMethodField()
    sets = serializers.SerializerMethodField()
    reps = serializers.SerializerMethodField()
    rest = serializers.SerializerMethodField()
    video = serializers.SerializerMethodField()
    video_hd = serializers.SerializerMethodField()
    videos = serializers.SerializerMethodField()
    difficulty = serializers.SerializerMethodField()
    hykx_section = serializers.SerializerMethodField()
    attribution = serializers.SerializerMethodField()
    is_free = serializers.SerializerMethodField()

    class Meta:
        model = WorkoutPlanExercise
        fields = [
            'id', 'order', 'title', 'subtitle', 'target_muscles', 'description',
            'time_seconds', 'time_display', 'workout_id', 'image',
            'video', 'video_hd', 'videos', 'difficulty', 'hykx_section', 'attribution', 'is_free',
            'instructions', 'sets', 'reps', 'rest',
            'plan_day', 'day_number', 'day_name', 'muscle_group',
            'difficulty_level', 'ulc', 'movement_pattern', 'modality', 'joint',
        ]

    @extend_schema_field(serializers.CharField())
    def get_time_display(self, obj):
        return f"{obj.time_seconds}s"

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_video(self, obj):
        return resolve_workout_video(getattr(obj, 'workout', None), self.context.get('request'))

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_video_hd(self, obj):
        w = getattr(obj, 'workout', None)
        url = (getattr(w, 'video_url_hd', '') or '').strip() if w else ''
        request = self.context.get('request')
        if url and request and url.startswith('/'):
            return request.build_absolute_uri(url)
        return url or None

    @VIDEOS_SCHEMA
    def get_videos(self, obj):
        w = getattr(obj, 'workout', None)
        return resolve_workout_videos(w, self.context.get('request')) if w else None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_difficulty(self, obj):
        w = getattr(obj, 'workout', None)
        return w.level if w else (obj.difficulty_level or '').lower() or None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_hykx_section(self, obj):
        w = getattr(obj, 'workout', None)
        return (w.hykx_section if w and w.hykx_section else (obj.ulc or '').lower()) or None

    @extend_schema_field(serializers.CharField())
    def get_attribution(self, obj):
        w = getattr(obj, 'workout', None)
        return w.attribution if w else ''

    @extend_schema_field(serializers.BooleanField())
    def get_is_free(self, obj):
        return True  # exercises inside a New to Fitness plan are always free

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_workout_id(self, obj):
        if getattr(obj, 'workout_id', None):
            return obj.workout_id
        from .models import Workout
        w = Workout.objects.filter(is_active=True, title__iexact=obj.title).first()
        if not w:
            w = Workout.objects.filter(is_active=True, title__icontains=obj.title).first()
        return w.id if w else None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        if getattr(obj, 'workout', None):
            return resolve_workout_image(obj.workout, self.context.get('request'))
        return pick_workout_network_image(
            title=obj.title or '',
            muscle_group=obj.muscle_group or ' '.join(obj.target_muscles or []),
            body_region=(obj.ulc or '').lower(),
        )

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_instructions(self, obj):
        if getattr(obj, 'workout', None):
            steps = list(obj.workout.steps.order_by('order').values_list('description', flat=True))
            if steps:
                return steps
        return [obj.description] if obj.description else []

    @extend_schema_field(serializers.CharField())
    def get_sets(self, obj):
        if getattr(obj, 'workout', None) and obj.workout.sets:
            return obj.workout.sets
        return '3-4'

    @extend_schema_field(serializers.CharField())
    def get_reps(self, obj):
        if getattr(obj, 'workout', None) and obj.workout.reps:
            return obj.workout.reps
        return '8-12'

    @extend_schema_field(serializers.CharField())
    def get_rest(self, obj):
        if getattr(obj, 'workout', None) and obj.workout.rest:
            return obj.workout.rest
        return '60s'


class WorkoutPlanDaySerializer(serializers.ModelSerializer):
    exercise_count = serializers.SerializerMethodField()
    exercises = serializers.SerializerMethodField()

    class Meta:
        model = WorkoutPlanDay
        fields = [
            'id', 'day_number', 'day_name', 'split_name', 'title', 'focus',
            'is_rest_day', 'rest_note', 'order', 'exercise_count', 'exercises',
        ]

    @extend_schema_field(serializers.IntegerField())
    def get_exercise_count(self, obj):
        return 0 if obj.is_rest_day else obj.exercises.count()

    @extend_schema_field(WorkoutPlanExerciseSerializer(many=True))
    def get_exercises(self, obj):
        if obj.is_rest_day:
            return []
        return WorkoutPlanExerciseSerializer(obj.exercises.all().order_by('order'), many=True, context=self.context).data


class WorkoutPlanListSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    exercise_count = serializers.IntegerField(source='exercises.count', read_only=True)
    duration_minutes = serializers.IntegerField(read_only=True)
    duration_display = serializers.SerializerMethodField()
    calories_burn = serializers.IntegerField(source='estimated_calories', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)
    subtitle = serializers.SerializerMethodField()
    level_display = serializers.SerializerMethodField()

    total_days = serializers.IntegerField(source='plan_days.count', read_only=True)

    class Meta:
        model = WorkoutPlan
        fields = [
            'id', 'title', 'description', 'image', 'goal', 'location',
            'min_session_duration', 'max_session_duration', 'min_days_per_week', 'max_days_per_week',
            'total_time_seconds', 'duration_minutes', 'duration_display', 'level', 'level_display',
            'estimated_calories', 'calories_burn', 'equipment_note', 'category', 'category_name',
            'subtitle', 'total_days', 'exercise_count',
        ]

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_plan_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.CharField())
    def get_duration_display(self, obj):
        return f"{obj.duration_minutes} min"

    @extend_schema_field(serializers.CharField())
    def get_subtitle(self, obj):
        dur = f"{obj.duration_minutes} min"
        lvl = (obj.level or 'beginner').capitalize()
        cat = obj.category.name if obj.category else ''
        parts = [p for p in [dur, cat, lvl] if p]
        return ' • '.join(parts)

    @extend_schema_field(serializers.CharField())
    def get_level_display(self, obj):
        lvl = (obj.level or '').lower()
        if lvl == 'beginner':
            return 'BGN'
        elif lvl == 'intermediate':
            return 'INT'
        elif lvl == 'hard':
            return 'ADV'
        return (obj.level or 'BGN').upper()


class WorkoutPlanDetailSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    exercises = WorkoutPlanExerciseSerializer(many=True, read_only=True)
    schedule = WorkoutPlanDaySerializer(source='plan_days', many=True, read_only=True)
    total_days = serializers.IntegerField(source='plan_days.count', read_only=True)
    exercise_count = serializers.IntegerField(source='exercises.count', read_only=True)
    duration_minutes = serializers.IntegerField(read_only=True)
    duration_display = serializers.SerializerMethodField()
    calories_burn = serializers.IntegerField(source='estimated_calories', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)
    subtitle = serializers.SerializerMethodField()
    level_display = serializers.SerializerMethodField()

    class Meta:
        model = WorkoutPlan
        fields = [
            'id', 'title', 'description', 'image', 'goal', 'location',
            'min_session_duration', 'max_session_duration', 'min_days_per_week', 'max_days_per_week',
            'total_time_seconds', 'duration_minutes', 'duration_display', 'level', 'level_display',
            'estimated_calories', 'calories_burn', 'equipment_note', 'category', 'category_name',
            'subtitle', 'total_days', 'exercise_count', 'schedule', 'exercises',
        ]

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_plan_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.CharField())
    def get_duration_display(self, obj):
        return f"{obj.duration_minutes} min"

    @extend_schema_field(serializers.CharField())
    def get_subtitle(self, obj):
        cat = obj.category.name if obj.category else ''
        eq = obj.equipment_note or 'No equipment'
        lvl = (obj.level or 'beginner').capitalize()
        parts = [p for p in [eq, cat, lvl] if p]
        return ' • '.join(parts)

    @extend_schema_field(serializers.CharField())
    def get_level_display(self, obj):
        lvl = (obj.level or '').lower()
        if lvl == 'beginner':
            return 'BGN'
        elif lvl == 'intermediate':
            return 'INT'
        elif lvl == 'hard':
            return 'ADV'
        return (obj.level or 'BGN').upper()


class WorkoutPlanLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkoutPlanLog
        fields = ['id', 'plan', 'calories_burned', 'logged_at']
        read_only_fields = ['id', 'logged_at']


class WorkoutPlanAdminSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    image_upload = serializers.ImageField(write_only=True, required=False)
    exercises = WorkoutPlanExerciseSerializer(many=True, required=False)
    exercises_json = serializers.JSONField(write_only=True, required=False)

    class Meta:
        model = WorkoutPlan
        fields = [
            'id', 'title', 'description', 'image', 'image_upload', 'goal', 'location',
            'min_session_duration', 'max_session_duration', 'min_days_per_week', 'max_days_per_week',
            'total_time_seconds', 'level', 'estimated_calories', 'equipment_note', 'category', 'is_active',
            'exercises', 'exercises_json', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_plan_image(obj, self.context.get('request'))

    def validate_exercises_json(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError('Expected a list of plan exercises.')
        serializer = WorkoutPlanExerciseSerializer(data=value, many=True)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def create(self, validated_data):
        image = validated_data.pop('image_upload', None)
        exercises_data = validated_data.pop('exercises_json', validated_data.pop('exercises', []))
        plan = WorkoutPlan.objects.create(**validated_data)
        if image:
            plan.image = image
            plan.save()
        for ex in exercises_data:
            WorkoutPlanExercise.objects.create(plan=plan, **ex)
        return plan

    def update(self, instance, validated_data):
        image = validated_data.pop('image_upload', None)
        exercises_data = validated_data.pop('exercises_json', validated_data.pop('exercises', None))
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if image:
            instance.image = image
        instance.save()
        if exercises_data is not None:
            instance.exercises.all().delete()
            for ex in exercises_data:
                WorkoutPlanExercise.objects.create(plan=instance, **ex)
        return instance


# ─── Dashboard ────────────────────────────────────────────────────────────────

class DashboardWorkoutSerializer(WorkoutDetailSerializer):
    duration_display = serializers.SerializerMethodField()
    level_display = serializers.SerializerMethodField()
    subtitle = serializers.SerializerMethodField()
    plan_id = serializers.SerializerMethodField()

    class Meta(WorkoutDetailSerializer.Meta):
        fields = WorkoutDetailSerializer.Meta.fields + [
            'duration_display', 'level_display', 'subtitle', 'plan_id',
        ]

    @extend_schema_field(serializers.CharField())
    def get_duration_display(self, obj):
        return f"{obj.duration_minutes} min"

    @extend_schema_field(serializers.CharField())
    def get_level_display(self, obj):
        return (obj.level or 'Beginner').capitalize()

    @extend_schema_field(serializers.CharField())
    def get_subtitle(self, obj):
        dur = f"{obj.duration_minutes} min"
        lvl = (obj.level or 'Beginner').capitalize()
        return f"{dur} , {lvl}"

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_plan_id(self, obj):
        # 1. Exact title match
        plan = WorkoutPlan.objects.filter(is_active=True, title__iexact=obj.title).first()
        if plan:
            return plan.id

        # 2. Case-insensitive contains
        plan = WorkoutPlan.objects.filter(is_active=True, title__icontains=obj.title).first()
        if plan:
            return plan.id

        # 3. Reverse substring match (plan title inside obj title or vice versa)
        active_plans = list(WorkoutPlan.objects.filter(is_active=True))
        for p in active_plans:
            if p.title.lower() in obj.title.lower() or obj.title.lower() in p.title.lower():
                return p.id

        # 4. Known keyword fallbacks
        lower = obj.title.lower()
        if 'burn' in lower or 'bodyweight' in lower:
            plan = next((p for p in active_plans if 'burn' in p.title.lower() or 'bodyweight' in p.title.lower()), None)
            if plan:
                return plan.id
        if 'yoga' in lower:
            plan = next((p for p in active_plans if 'yoga' in p.title.lower()), None)
            if plan:
                return plan.id
        if 'squat' in lower:
            plan = next((p for p in active_plans if 'squat' in p.title.lower()), None)
            if plan:
                return plan.id
        if 'mobility' in lower or 'lose body' in lower:
            plan = next((p for p in active_plans if 'mobility' in p.title.lower()), None)
            if plan:
                return plan.id

        # 5. Longest word matches
        words = [w for w in obj.title.split() if len(w) >= 4]
        for w in words:
            for p in active_plans:
                if w.lower() in p.title.lower():
                    return p.id
        return None


class DashboardCategorySerializer(serializers.Serializer):
    name = serializers.CharField()
    workouts = DashboardWorkoutSerializer(many=True)
    plans = WorkoutPlanListSerializer(many=True, required=False)


class RecentActivitySerializer(serializers.Serializer):
    id = serializers.SerializerMethodField()
    workout_id = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    time = serializers.SerializerMethodField()
    duration_minutes = serializers.SerializerMethodField()
    duration_display = serializers.SerializerMethodField()
    subtitle = serializers.SerializerMethodField()
    sets_count = serializers.SerializerMethodField()
    sets_display = serializers.SerializerMethodField()

    @extend_schema_field(serializers.IntegerField())
    def get_id(self, obj):
        return obj['id'] if isinstance(obj, dict) else obj.id

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_workout_id(self, obj):
        if isinstance(obj, dict):
            return obj.get('workout_id')
        return obj.workout.id if obj.workout else None

    @extend_schema_field(serializers.CharField())
    def get_title(self, obj):
        if isinstance(obj, dict):
            return obj.get('title', '')
        return obj.workout.title if obj.workout else ''

    @extend_schema_field(serializers.CharField())
    def get_time(self, obj):
        if isinstance(obj, dict):
            return obj.get('time', 'Today')
        from django.utils import timezone
        diff = timezone.now() - obj.logged_at
        days = diff.days
        if days == 0:
            return 'Today'
        elif days == 1:
            return 'Yesterday'
        elif days < 7:
            return f'{days} days ago'
        elif days < 30:
            weeks = max(1, days // 7)
            return f'{weeks} week{"s" if weeks > 1 else ""} ago'
        else:
            months = max(1, days // 30)
            return f'{months} month{"s" if months > 1 else ""} ago'

    @extend_schema_field(serializers.IntegerField())
    def get_duration_minutes(self, obj):
        if isinstance(obj, dict):
            return obj.get('duration_minutes', 0)
        return obj.duration_minutes or (obj.workout.duration_minutes if obj.workout else 0)

    @extend_schema_field(serializers.CharField())
    def get_duration_display(self, obj):
        if isinstance(obj, dict):
            return obj.get('duration_display', f"{obj.get('duration_minutes', 0)} min")
        mins = self.get_duration_minutes(obj)
        return f"{mins} min"

    @extend_schema_field(serializers.CharField())
    def get_subtitle(self, obj):
        if isinstance(obj, dict):
            return obj.get('subtitle', '')
        t = self.get_time(obj)
        mins = self.get_duration_minutes(obj)
        return f"{t} , {mins} min"

    @extend_schema_field(serializers.IntegerField())
    def get_sets_count(self, obj):
        if isinstance(obj, dict):
            return obj.get('sets_count', 0)
        return obj.sets.count()

    @extend_schema_field(serializers.CharField())
    def get_sets_display(self, obj):
        if isinstance(obj, dict):
            return obj.get('sets_display', '')
        count = self.get_sets_count(obj)
        return f"{count} set{'s' if count != 1 else ''}"


# ─── Educational Content ──────────────────────────────────────────────────────

class EducationalContentSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    equipment_details = serializers.SerializerMethodField()

    class Meta:
        model = EducationalContent
        fields = [
            'id', 'title', 'content_type', 'description', 'content_url',
            'image', 'equipment_details', 'created_at',
        ]

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_plan_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_equipment_details(self, obj):
        return [
            {
                'id': eq.id,
                'title': eq.title,
                'name': eq.title,
                'image': resolve_equipment_image(eq, self.context.get('request')),
            }
            for eq in obj.equipment.all()
        ]


# ─── Dashboard ────────────────────────────────────────────────────────────────

class DashboardSerializer(serializers.Serializer):
    username = serializers.CharField()
    name = serializers.CharField(required=False, allow_blank=True)
    initials = serializers.CharField(required=False, allow_blank=True)
    profile_image = serializers.CharField(required=False, allow_null=True)
    greeting = serializers.CharField()
    streak_days = serializers.IntegerField()
    streak_display = serializers.CharField(required=False)
    weekly_completed = serializers.IntegerField()
    weekly_goal = serializers.IntegerField()
    this_week_display = serializers.CharField(required=False)
    calories_burned = serializers.IntegerField()
    calories_burned_display = serializers.CharField(required=False)
    daily_activity = serializers.DictField(required=False)
    recent_activity = RecentActivitySerializer(many=True)
    tabs = serializers.ListField(child=serializers.CharField())
    workout_profile = serializers.DictField(required=False, allow_null=True)
    for_you = DashboardWorkoutSerializer(many=True)
    for_you_plans = WorkoutPlanListSerializer(many=True, required=False)
    warm_up = DashboardWorkoutSerializer(many=True)
    warm_up_workouts = DashboardWorkoutSerializer(many=True, required=False)
    warm_up_plans = WorkoutPlanListSerializer(many=True, required=False)
    perfect_for_home = DashboardWorkoutSerializer(many=True)
    perfect_for_home_plans = WorkoutPlanListSerializer(many=True, required=False)
    browse = DashboardCategorySerializer(many=True)
    browse_plans = WorkoutPlanListSerializer(many=True, required=False)
    expert_tips = EducationalContentSerializer(many=True, required=False)
    trending = DashboardWorkoutSerializer(many=True, required=False)
    trending_plans = WorkoutPlanListSerializer(many=True, required=False)
    plans = WorkoutPlanListSerializer(many=True, required=False)


# ─── Equipment Scan ───────────────────────────────────────────────────────────

class ScanWorkoutSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='title', read_only=True)
    image = serializers.SerializerMethodField()
    video = serializers.SerializerMethodField()

    class Meta:
        model = Workout
        fields = ['id', 'title', 'name', 'image', 'video', 'description', 'level', 'duration_minutes']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_workout_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_video(self, obj):
        return resolve_workout_video(obj, self.context.get('request'))


class ScanEquipmentMatchSerializer(serializers.Serializer):
    equipment = serializers.SerializerMethodField()
    confidence = serializers.FloatField()

    @extend_schema_field(serializers.DictField(allow_null=True))
    def get_equipment(self, obj):
        eq = obj.get('equipment')
        if not eq:
            return None
        return {
            'id': eq.id,
            'title': eq.title,
            'name': eq.title,
            'description': eq.description,
            'image': eq.image.url if eq.image else None,
        }


class EquipmentScanResultSerializer(serializers.Serializer):
    scan_id = serializers.IntegerField(required=False)
    status = serializers.CharField(default='completed')
    match = ScanEquipmentMatchSerializer(allow_null=True, required=False)
    recommended_exercises = ScanWorkoutSerializer(many=True)
    recommended_workouts = ScanWorkoutSerializer(many=True)
    recommended_content = EducationalContentSerializer(many=True, required=False)
    equipment_image = serializers.CharField(allow_null=True, required=False)


# ─── Workout Sessions ─────────────────────────────────────────────────────────

class WorkoutSessionSetSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkoutSessionSet
        fields = ['id', 'set_number', 'weight_kg', 'reps', 'is_completed', 'created_at']
        read_only_fields = ['id', 'created_at']


class WorkoutSessionCardioSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkoutSessionCardio
        fields = ['id', 'duration_seconds', 'distance_km', 'speed_kmh', 'incline_percent', 'created_at']
        read_only_fields = ['id', 'created_at']


class WorkoutSessionExerciseSerializer(serializers.ModelSerializer):
    exercise_id = serializers.IntegerField(source='exercise.id', read_only=True)
    title = serializers.SerializerMethodField()
    name = serializers.SerializerMethodField()
    subtitle = serializers.SerializerMethodField()
    muscles = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    is_done = serializers.SerializerMethodField()
    log_type = serializers.SerializerMethodField()
    category_name = serializers.SerializerMethodField()
    recommendation = serializers.SerializerMethodField()
    time_display = serializers.SerializerMethodField()
    target_minutes = serializers.SerializerMethodField()
    target_seconds = serializers.SerializerMethodField()
    timer_presets = serializers.SerializerMethodField()
    sets = WorkoutSessionSetSerializer(many=True, read_only=True)
    cardio_logs = WorkoutSessionCardioSerializer(many=True, read_only=True)

    class Meta:
        model = WorkoutSessionExercise
        fields = [
            'id', 'exercise_id', 'title', 'name', 'subtitle', 'muscles', 'image',
            'order', 'status', 'is_done', 'log_type', 'category_name', 'recommendation',
            'target_time_seconds', 'time_display', 'target_minutes', 'target_seconds',
            'timer_presets', 'note', 'started_at', 'completed_at', 'sets', 'cardio_logs',
        ]

    @extend_schema_field(serializers.CharField())
    def get_title(self, obj):
        return obj.display_title

    @extend_schema_field(serializers.CharField())
    def get_name(self, obj):
        return obj.display_title

    @extend_schema_field(serializers.CharField())
    def get_subtitle(self, obj):
        return obj.display_subtitle

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_muscles(self, obj):
        if obj.exercise and obj.exercise.target_muscles:
            return obj.exercise.target_muscles
        return [obj.subtitle] if obj.subtitle else []

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return obj.exercise.image.url if (obj.exercise and obj.exercise.image) else None

    @extend_schema_field(serializers.BooleanField())
    def get_is_done(self, obj):
        return obj.status == 'completed'

    @extend_schema_field(serializers.CharField())
    def get_time_display(self, obj):
        return f"{obj.target_time_seconds}s"

    @extend_schema_field(serializers.CharField())
    def get_target_minutes(self, obj):
        return str(obj.target_time_seconds // 60).zfill(2)

    @extend_schema_field(serializers.CharField())
    def get_target_seconds(self, obj):
        return str(obj.target_time_seconds % 60).zfill(2)

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_timer_presets(self, obj):
        mins = str(obj.target_time_seconds // 60).zfill(2)
        secs = str(obj.target_time_seconds % 60).zfill(2)
        return [mins, secs]

    @extend_schema_field(serializers.CharField())
    def get_category_name(self, obj):
        if obj.exercise and obj.exercise.category:
            return obj.exercise.category.name
        return ''

    @extend_schema_field(serializers.CharField())
    def get_log_type(self, obj):
        return determine_log_type(
            workout=obj.exercise,
            custom_title=obj.custom_title,
            target_time_seconds=obj.target_time_seconds,
        )

    @extend_schema_field(serializers.DictField())
    def get_recommendation(self, obj):
        if obj.exercise:
            rest_sec = 60
            if obj.exercise.rest:
                digits = ''.join(c for c in obj.exercise.rest.split('-')[0] if c.isdigit())
                if digits:
                    rest_sec = int(digits)
            sets_val = 3
            if obj.exercise.sets:
                s_digits = ''.join(c for c in obj.exercise.sets.split('-')[0] if c.isdigit())
                if s_digits:
                    sets_val = int(s_digits)
            return {
                'sets': sets_val,
                'reps': obj.exercise.reps or '6-12',
                'rest_seconds': rest_sec,
            }
        return {'sets': 3, 'reps': '6-12', 'rest_seconds': 60}


class WorkoutSessionSerializer(serializers.ModelSerializer):
    session_id = serializers.IntegerField(source='id', read_only=True)
    plan_id = serializers.IntegerField(source='plan.id', read_only=True, allow_null=True)
    plan_title = serializers.CharField(source='plan.title', read_only=True, allow_null=True)
    elapsed_seconds = serializers.IntegerField(read_only=True)
    timer_display = serializers.SerializerMethodField()
    has_active_session = serializers.SerializerMethodField()
    is_paused = serializers.SerializerMethodField()
    total_exercises = serializers.SerializerMethodField()
    completed_exercises = serializers.SerializerMethodField()
    current_exercise = WorkoutDetailSerializer(read_only=True)
    next_exercise = serializers.SerializerMethodField()
    exercises = WorkoutSessionExerciseSerializer(source='session_exercises', many=True, read_only=True)
    total_volume_display = serializers.SerializerMethodField()

    class Meta:
        model = WorkoutSession
        fields = [
            'session_id', 'id', 'title', 'status', 'has_active_session', 'is_paused',
            'plan_id', 'plan_title', 'workout_day', 'day_number', 'workout_date',
            'started_at', 'completed_at', 'duration_seconds', 'elapsed_seconds',
            'timer_display', 'calories_burned', 'total_volume', 'total_volume_display',
            'total_sets', 'exercise_count', 'muscle_groups', 'note',
            'total_exercises', 'completed_exercises',
            'current_exercise', 'next_exercise', 'exercises', 'created_at',
        ]

    @extend_schema_field(serializers.CharField())
    def get_total_volume_display(self, obj):
        vol = float(obj.total_volume or 0)
        return f"{int(vol):,} kg" if vol.is_integer() else f"{vol:,.1f} kg"

    @extend_schema_field(serializers.CharField())
    def get_timer_display(self, obj):
        sec = obj.elapsed_seconds
        mins = sec // 60
        remainder = sec % 60
        return f"{str(mins).zfill(2)}:{str(remainder).zfill(2)}"

    @extend_schema_field(serializers.BooleanField())
    def get_has_active_session(self, obj):
        return obj.status in ('in_progress', 'paused')

    @extend_schema_field(serializers.BooleanField())
    def get_is_paused(self, obj):
        return obj.status == 'paused'

    @extend_schema_field(serializers.IntegerField())
    def get_total_exercises(self, obj):
        return obj.session_exercises.count()

    @extend_schema_field(serializers.IntegerField())
    def get_completed_exercises(self, obj):
        return obj.session_exercises.filter(status='completed').count()

    @extend_schema_field(serializers.DictField(allow_null=True))
    def get_next_exercise(self, obj):
        next_entry = obj.session_exercises.filter(status='pending').order_by('order').first()
        if next_entry:
            return {
                'id': next_entry.exercise.id,
                'title': next_entry.display_title,
                'order': next_entry.order,
                'target_time_seconds': next_entry.target_time_seconds,
            }
        return None


# ─── Progress & Analytics ─────────────────────────────────────────────────────

class PersonalRecordSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source='exercise_name', read_only=True)
    weight_display = serializers.SerializerMethodField()
    date_display = serializers.SerializerMethodField()
    equipment = serializers.CharField(source='equipment_note', read_only=True)

    class Meta:
        model = PersonalRecord
        fields = [
            'id', 'title', 'exercise_name', 'weight_kg', 'weight_display',
            'reps', 'achieved_date', 'date_display', 'equipment',
            'delta_display', 'icon',
        ]

    @extend_schema_field(serializers.CharField())
    def get_weight_display(self, obj):
        val = float(obj.weight_kg if hasattr(obj, 'weight_kg') else obj.get('weight_kg', 0))
        return f"{int(val) if val.is_integer() else val} kg"

    @extend_schema_field(serializers.CharField())
    def get_date_display(self, obj):
        achieved_date = obj.achieved_date if hasattr(obj, 'achieved_date') else obj.get('achieved_date')
        if not achieved_date:
            return ""
        if isinstance(achieved_date, str):
            from datetime import date
            try:
                achieved_date = date.fromisoformat(achieved_date)
            except Exception:
                pass
        date_str = achieved_date.strftime("%b %d") if hasattr(achieved_date, 'strftime') else str(achieved_date)
        eq = obj.equipment_note if hasattr(obj, 'equipment_note') else obj.get('equipment_note', '')
        if eq:
            return f"{date_str} · {eq}"
        return date_str


class ProgressMetricItemSerializer(serializers.Serializer):
    value = serializers.IntegerField(required=False)
    value_minutes = serializers.IntegerField(required=False)
    value_days = serializers.IntegerField(required=False)
    display = serializers.CharField()
    subtitle = serializers.CharField()
    delta = serializers.CharField(required=False)
    trend_direction = serializers.CharField()


class ProgressMetricsSerializer(serializers.Serializer):
    workouts = ProgressMetricItemSerializer()
    avg_duration = ProgressMetricItemSerializer()
    total_sets = ProgressMetricItemSerializer()
    best_streak = ProgressMetricItemSerializer()


class ProgressChartPointSerializer(serializers.Serializer):
    date = serializers.CharField()
    label = serializers.CharField()
    volume = serializers.FloatField()


class ProgressResponseSerializer(serializers.Serializer):
    period = serializers.CharField()
    date_range_display = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    total_volume_lifted = serializers.FloatField()
    total_volume_display = serializers.CharField()
    volume_unit = serializers.CharField()
    volume_subtitle = serializers.CharField()
    volume_trend_direction = serializers.CharField()
    volume_delta_display = serializers.CharField()
    volume_chart = ProgressChartPointSerializer(many=True)
    metrics = ProgressMetricsSerializer()
    personal_records = PersonalRecordSerializer(many=True)



# ============================================================================
# FitTrack Specialized Serializers (v1 API)
# ============================================================================

class FitTrackCategorySerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    workout_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'body_region', 'icon', 'image', 'workout_count']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_category_image(obj, self.context.get('request'))


class FitTrackWorkoutEquipmentSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Equipment
        fields = ['id', 'title', 'description', 'image']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_equipment_image(obj, self.context.get('request'))


class FitTrackWorkoutStepSerializer(serializers.ModelSerializer):
    step_number = serializers.IntegerField(source='order', read_only=True)
    text = serializers.CharField(source='description', read_only=True)

    class Meta:
        model = WorkoutStep
        fields = ['id', 'order', 'step_number', 'description', 'text']


class FitTrackWorkoutListSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='title', read_only=True)
    slug = serializers.CharField(read_only=True)
    thumbnail_url = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    video = serializers.SerializerMethodField()
    videos = serializers.SerializerMethodField()
    category = serializers.SerializerMethodField()
    body_part = serializers.SerializerMethodField()
    body_region = serializers.SerializerMethodField()
    difficulty = serializers.CharField(source='level', read_only=True)
    equipment_requirements = serializers.SerializerMethodField()
    equipment_names = serializers.SerializerMethodField()
    short_description = serializers.CharField(source='description', read_only=True)
    is_bookmarked = serializers.SerializerMethodField()

    class Meta:
        model = Workout
        fields = [
            'id', 'name', 'title', 'slug', 'thumbnail_url', 'image', 'video', 'videos',
            'category', 'body_part', 'body_region', 'sets', 'reps', 'rest',
            'duration_minutes', 'calories', 'difficulty', 'level',
            'target_muscles', 'equipment_requirements', 'equipment_names',
            'short_description', 'is_bookmarked',
        ]

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_thumbnail_url(self, obj):
        return resolve_workout_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_image(self, obj):
        return resolve_workout_image(obj, self.context.get('request'))

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_video(self, obj):
        return resolve_workout_video(obj, self.context.get('request'))

    @VIDEOS_SCHEMA
    def get_videos(self, obj):
        return resolve_workout_videos(obj, self.context.get('request'))

    @extend_schema_field(serializers.DictField(allow_null=True))
    def get_category(self, obj):
        if not obj.category:
            return None
        return {
            'id': obj.category.id,
            'name': obj.category.name,
            'slug': obj.category.slug,
            'body_region': obj.category.body_region,
            'icon': obj.category.icon,
        }

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_body_part(self, obj):
        return obj.category.name if obj.category else None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_body_region(self, obj):
        return obj.category.body_region if obj.category else None

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_equipment_requirements(self, obj):
        return list(obj.equipment.values_list('title', flat=True))

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_equipment_names(self, obj):
        return list(obj.equipment.values_list('title', flat=True))

    @extend_schema_field(serializers.BooleanField())
    def get_is_bookmarked(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.bookmarks.filter(user=request.user).exists()
        return False


class FitTrackWorkoutDetailSerializer(FitTrackWorkoutListSerializer):
    instructions = FitTrackWorkoutStepSerializer(source='steps', many=True, read_only=True)
    required_equipment = FitTrackWorkoutEquipmentSerializer(source='equipment', many=True, read_only=True)
    description = serializers.SerializerMethodField()

    class Meta(FitTrackWorkoutListSerializer.Meta):
        fields = FitTrackWorkoutListSerializer.Meta.fields + [
            'description', 'instructions', 'required_equipment',
        ]

    @extend_schema_field(serializers.CharField())
    def get_description(self, obj):
        first_step = obj.steps.first()
        if first_step and first_step.description:
            return first_step.description
        target = ', '.join(obj.target_muscles) if obj.target_muscles else (obj.category.name if obj.category else 'full body')
        return f"{obj.title} workout targeting {target}."


class FitTrackWorkoutSetInputSerializer(serializers.Serializer):
    kg = serializers.DecimalField(max_digits=6, decimal_places=2, required=False, allow_null=True, default=0)
    reps = serializers.IntegerField(required=False, allow_null=True, default=0)
    is_checked = serializers.BooleanField(required=False, default=True)


class FitTrackWorkoutCompleteSerializer(serializers.Serializer):
    duration_minutes = serializers.IntegerField(required=False, default=0, min_value=0)
    calories_burned = serializers.IntegerField(required=False, default=0, min_value=0)
    note = serializers.CharField(required=False, allow_blank=True, default='')
    completed_sets = FitTrackWorkoutSetInputSerializer(many=True, required=False, default=list)


class FitTrackWorkoutHistoryItemSerializer(serializers.ModelSerializer):
    workout_id = serializers.IntegerField(source='workout.id', read_only=True)
    workout_title = serializers.CharField(source='workout.title', read_only=True)
    workout_slug = serializers.CharField(source='workout.slug', read_only=True)
    workout_image = serializers.SerializerMethodField()
    category_name = serializers.CharField(source='workout.category.name', read_only=True, allow_null=True)
    sets = serializers.SerializerMethodField()

    class Meta:
        model = WorkoutLog
        fields = [
            'id', 'workout_id', 'workout_title', 'workout_slug', 'workout_image',
            'category_name', 'duration_minutes', 'calories_burned', 'note',
            'logged_at', 'sets',
        ]

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_workout_image(self, obj):
        return resolve_workout_image(obj.workout, self.context.get('request')) if obj.workout else None

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_sets(self, obj):
        return [
            {
                'id': s.id,
                'kg': float(s.kg) if s.kg is not None else 0.0,
                'reps': s.reps or 0,
                'is_checked': s.is_checked,
            }
            for s in obj.sets.all()
        ]



# ─── Workout Session Recording & Progress Summary Serializers ──────────────────

class WorkoutSessionRecordSetInputSerializer(serializers.Serializer):
    set_number = serializers.IntegerField(required=False, default=1)
    weight_kg = serializers.DecimalField(max_digits=6, decimal_places=2, required=False, allow_null=True, default=0)
    reps = serializers.IntegerField(required=False, allow_null=True, default=0)
    is_completed = serializers.BooleanField(required=False, default=True)


class WorkoutSessionRecordExerciseInputSerializer(serializers.Serializer):
    workout_id = serializers.IntegerField(required=False, allow_null=True)
    exercise_id = serializers.IntegerField(required=False, allow_null=True)
    custom_title = serializers.CharField(required=False, allow_blank=True, default='')
    target_time_seconds = serializers.IntegerField(required=False, default=45)
    note = serializers.CharField(required=False, allow_blank=True, default='')
    sets = WorkoutSessionRecordSetInputSerializer(many=True, required=False, default=list)


class WorkoutSessionRecordSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField(required=False, allow_null=True)
    workout_id = serializers.IntegerField(required=False, allow_null=True)
    title = serializers.CharField(required=False, allow_blank=True, default='')
    workout_day = serializers.CharField(required=False, allow_blank=True, default='')
    day_number = serializers.IntegerField(required=False, allow_null=True)
    workout_date = serializers.DateField(required=False)
    duration_minutes = serializers.IntegerField(required=False, default=15)
    duration_seconds = serializers.IntegerField(required=False, default=0)
    calories_burned = serializers.IntegerField(required=False, default=0)
    note = serializers.CharField(required=False, allow_blank=True, default='')
    exercises = WorkoutSessionRecordExerciseInputSerializer(many=True, required=False, default=list)


class WorkoutDailyBreakdownSerializer(serializers.Serializer):
    date = serializers.DateField()
    day_name = serializers.CharField()
    workouts_count = serializers.IntegerField()
    duration_minutes = serializers.IntegerField()
    volume_kg = serializers.FloatField()
    sets = serializers.IntegerField()
    exercise_count = serializers.IntegerField()
    muscle_groups = serializers.ListField(child=serializers.CharField())


class WorkoutProgressSummaryItemSerializer(serializers.Serializer):
    workouts_count = serializers.IntegerField()
    exercise_count = serializers.IntegerField()
    total_duration_minutes = serializers.IntegerField()
    total_volume_kg = serializers.FloatField()
    total_volume_display = serializers.CharField()
    total_sets = serializers.IntegerField()
    calories_burned = serializers.IntegerField()
    muscle_groups_trained = serializers.ListField(child=serializers.CharField())


class WorkoutProgressSummaryResponseSerializer(serializers.Serializer):
    period = serializers.CharField()
    is_single_day = serializers.BooleanField()
    date_range = serializers.DictField()
    workout_date = serializers.DateField(allow_null=True)
    summary = WorkoutProgressSummaryItemSerializer()
    daily_breakdown = WorkoutDailyBreakdownSerializer(many=True)
    sessions = WorkoutSessionSerializer(many=True)
    best_streak_days = serializers.IntegerField()
