from django.contrib import admin
from django.utils.html import format_html
from .models import (
    Category, Equipment, Workout, WorkoutStep,
    WorkoutBookmark, WorkoutLog, WorkoutSet, CardioLog, UserStreak,
    WorkoutPlan, WorkoutPlanExercise, WorkoutPlanLog,
    EducationalContent, WorkoutSession, WorkoutSessionExercise,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'equipment_count', 'workout_count', 'created_at']
    search_fields = ['name']

    def equipment_count(self, obj):
        return obj.equipment.count()
    equipment_count.short_description = 'Equipment'

    def workout_count(self, obj):
        return obj.workouts.count()
    workout_count.short_description = 'Workouts'


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'total_scans', 'match_accuracy', 'linked_workouts', 'preview_image']
    list_filter = ['category']
    search_fields = ['title']
    readonly_fields = ['total_scans', 'match_accuracy', 'preview_image']

    def linked_workouts(self, obj):
        return obj.workouts.count()
    linked_workouts.short_description = 'Workouts'

    def preview_image(self, obj):
        if obj.image:
            return format_html('<img src="{}" height="50" />', obj.image.url)
        return '—'
    preview_image.short_description = 'Image'


class WorkoutStepInline(admin.TabularInline):
    model = WorkoutStep
    extra = 1
    ordering = ['order']


@admin.register(Workout)
class WorkoutAdmin(admin.ModelAdmin):
    list_display = ['title', 'level', 'flag', 'duration_minutes', 'category', 'is_active', 'created_at']
    list_filter = ['level', 'flag', 'category', 'is_active']
    search_fields = ['title']
    filter_horizontal = ['equipment']
    inlines = [WorkoutStepInline]
    actions = ['activate_workouts', 'deactivate_workouts']

    @admin.action(description='Activate selected workouts')
    def activate_workouts(self, request, queryset):
        queryset.update(is_active=True)

    @admin.action(description='Deactivate selected workouts')
    def deactivate_workouts(self, request, queryset):
        queryset.update(is_active=False)


class WorkoutSetInline(admin.TabularInline):
    model = WorkoutSet
    extra = 0


@admin.register(WorkoutLog)
class WorkoutLogAdmin(admin.ModelAdmin):
    list_display = ['user', 'workout', 'duration_minutes', 'calories_burned', 'logged_at']
    list_filter = ['logged_at']
    search_fields = ['user__email', 'workout__title']
    inlines = [WorkoutSetInline]
    readonly_fields = ['logged_at']


@admin.register(CardioLog)
class CardioLogAdmin(admin.ModelAdmin):
    list_display = ['user', 'workout', 'time_minutes', 'distance_km', 'speed_kmh', 'incline', 'logged_at']
    list_filter = ['logged_at']
    search_fields = ['user__email', 'workout__title']
    readonly_fields = ['logged_at']


@admin.register(UserStreak)
class UserStreakAdmin(admin.ModelAdmin):
    list_display = ['user', 'current_streak', 'last_logged_date']
    search_fields = ['user__email']
    readonly_fields = ['current_streak', 'last_logged_date']


@admin.register(WorkoutBookmark)
class WorkoutBookmarkAdmin(admin.ModelAdmin):
    list_display = ['user', 'workout', 'created_at']
    search_fields = ['user__email', 'workout__title']
    readonly_fields = ['created_at']


class WorkoutPlanExerciseInline(admin.TabularInline):
    model = WorkoutPlanExercise
    extra = 1
    ordering = ['order']


@admin.register(WorkoutPlan)
class WorkoutPlanAdmin(admin.ModelAdmin):
    list_display = ['title', 'level', 'total_time_seconds', 'is_active', 'created_at']
    list_filter = ['level', 'is_active']
    search_fields = ['title']
    inlines = [WorkoutPlanExerciseInline]


@admin.register(WorkoutPlanLog)
class WorkoutPlanLogAdmin(admin.ModelAdmin):
    list_display = ['user', 'plan', 'calories_burned', 'logged_at']
    search_fields = ['user__email', 'plan__title']
    readonly_fields = ['logged_at']


@admin.register(EducationalContent)
class EducationalContentAdmin(admin.ModelAdmin):
    list_display = ['title', 'content_type', 'created_at']
    list_filter = ['content_type']
    search_fields = ['title', 'description']
    filter_horizontal = ['equipment']


class WorkoutSessionExerciseInline(admin.TabularInline):
    model = WorkoutSessionExercise
    extra = 0
    ordering = ['order']


@admin.register(WorkoutSession)
class WorkoutSessionAdmin(admin.ModelAdmin):
    list_display = ['user', 'title', 'status', 'started_at', 'completed_at', 'duration_seconds', 'calories_burned']
    list_filter = ['status', 'started_at']
    search_fields = ['user__email', 'title']
    inlines = [WorkoutSessionExerciseInline]
