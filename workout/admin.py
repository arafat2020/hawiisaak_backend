from cloudinary import config as cloudinary_config
from cloudinary.models import CloudinaryField
from django import forms
from django.contrib import admin
from django.forms import BaseInlineFormSet
from unfold.admin import ModelAdmin, StackedInline, TabularInline
from django.utils.html import format_html
from .models import (
    Category, Equipment, Workout, WorkoutStep,
    WorkoutBookmark, WorkoutLog, WorkoutSet, CardioLog, UserStreak,
    WorkoutPlan, WorkoutPlanDay, WorkoutPlanExercise, WorkoutPlanLog,
    EducationalContent, WorkoutSession, WorkoutSessionExercise,
)
from .serializers import resolve_equipment_image, resolve_plan_image


class CatalogAdmin(ModelAdmin):
    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if isinstance(db_field, CloudinaryField) and not cloudinary_config().cloud_name:
            kwargs['widget'] = forms.FileInput
            field = super().formfield_for_dbfield(db_field, request, **kwargs)
            if field is not None:
                field.disabled = True
                field.help_text = 'Configure Cloudinary to upload media.'
            return field
        return super().formfield_for_dbfield(db_field, request, **kwargs)


@admin.register(Category)
class CategoryAdmin(CatalogAdmin):
    list_display = ['name', 'equipment_count', 'workout_count', 'created_at']
    search_fields = ['name']

    def equipment_count(self, obj):
        return obj.equipment.count()
    equipment_count.short_description = 'Equipment'

    def workout_count(self, obj):
        return obj.workouts.count()
    workout_count.short_description = 'Workouts'


@admin.register(Equipment)
class EquipmentAdmin(CatalogAdmin):
    list_display = ['equipment_name', 'category', 'total_scans', 'match_accuracy', 'linked_workouts']
    list_display_links = ('equipment_name',)
    list_select_related = ('category',)
    list_filter = ['category']
    search_fields = ['title']
    readonly_fields = ['total_scans', 'match_accuracy', 'preview_image']

    def linked_workouts(self, obj):
        return obj.workouts.count()
    linked_workouts.short_description = 'Workouts'

    class Media:
        css = {'all': ('workout/admin/equipment.css',)}

    @admin.display(description='Equipment', ordering='title')
    def equipment_name(self, obj):
        url = resolve_equipment_image(obj)
        thumbnail = ''
        if url and url.startswith(('https://', 'http://', '/')) and not url.startswith('//'):
            thumbnail = format_html(
                '<img src="{}" alt="" width="44" height="44" loading="lazy">', url,
            )
        return format_html(
            '<span class="equipment-list-item">'
            '<span class="equipment-thumbnail" aria-hidden="true">{}</span>'
            '<span class="equipment-name">{}</span></span>',
            thumbnail, obj.title,
        )

    @admin.display(description='Image preview')
    def preview_image(self, obj):
        url = resolve_equipment_image(obj)
        if url and url.startswith(('https://', 'http://', '/')) and not url.startswith('//'):
            return format_html(
                '<img class="equipment-preview" src="{}" alt="{}" width="192" loading="lazy">',
                url, obj.title,
            )
        return '—'


class WorkoutStepInline(TabularInline):
    model = WorkoutStep
    extra = 1
    ordering = ['order']


@admin.register(Workout)
class WorkoutAdmin(CatalogAdmin):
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


class WorkoutSetInline(TabularInline):
    model = WorkoutSet
    extra = 0


@admin.register(WorkoutLog)
class WorkoutLogAdmin(ModelAdmin):
    list_display = ['user', 'workout', 'duration_minutes', 'calories_burned', 'logged_at']
    list_filter = ['logged_at']
    search_fields = ['user__email', 'workout__title']
    inlines = [WorkoutSetInline]
    readonly_fields = ['logged_at']


@admin.register(CardioLog)
class CardioLogAdmin(ModelAdmin):
    list_display = ['user', 'workout', 'time_minutes', 'distance_km', 'speed_kmh', 'incline', 'logged_at']
    list_filter = ['logged_at']
    search_fields = ['user__email', 'workout__title']
    readonly_fields = ['logged_at']


@admin.register(UserStreak)
class UserStreakAdmin(ModelAdmin):
    list_display = ['user', 'current_streak', 'last_logged_date']
    search_fields = ['user__email']
    readonly_fields = ['current_streak', 'last_logged_date']


@admin.register(WorkoutBookmark)
class WorkoutBookmarkAdmin(ModelAdmin):
    list_display = ['user', 'workout', 'created_at']
    search_fields = ['user__email', 'workout__title']
    readonly_fields = ['created_at']


class WorkoutPlanDayInline(TabularInline):
    model = WorkoutPlanDay
    tab = True
    extra = 0
    ordering = ('day_number', 'order')


class WorkoutPlanExerciseFormSet(BaseInlineFormSet):
    def add_fields(self, form, index):
        super().add_fields(form, index)
        if 'plan_day' in form.fields:
            form.fields['plan_day'].queryset = WorkoutPlanDay.objects.filter(
                plan_id=self.instance.pk,
            ).using(self.instance._state.db)
            form.fields['plan_day'].help_text = 'Save new days before assigning exercises to them.'


class WorkoutPlanExerciseInline(StackedInline):
    model = WorkoutPlanExercise
    formset = WorkoutPlanExerciseFormSet
    tab = True
    collapsible = True
    extra = 0
    fieldsets = (
        (None, {'fields': (
            ('title', 'subtitle'), ('plan_day', 'order'), ('workout', 'time_seconds'),
            'description', 'target_muscles',
        )}),
        ('Exercise metadata', {'fields': (
            ('day_number', 'day_name'), ('muscle_group', 'difficulty_level'),
            ('ulc', 'movement_pattern'), ('modality', 'joint'),
        )}),
    )
    autocomplete_fields = ('workout',)
    ordering = ('plan_day__day_number', 'order', 'pk')


@admin.register(WorkoutPlan)
class WorkoutPlanAdmin(CatalogAdmin):
    list_display = ['title', 'level', 'location', 'total_time_seconds', 'is_active', 'created_at']
    list_filter = ['level', 'location', 'goal', 'is_active']
    search_fields = ['title', 'description']
    autocomplete_fields = ('category',)
    readonly_fields = ('cover_preview',)
    inlines = [WorkoutPlanDayInline, WorkoutPlanExerciseInline]
    actions = ['publish_plans', 'unpublish_plans']
    fieldsets = (
        ('Plan', {'fields': ('title', 'description', 'category', 'goal', 'level', 'location')}),
        ('Schedule', {'fields': (
            ('min_days_per_week', 'max_days_per_week'),
            ('min_session_duration', 'max_session_duration'),
            ('total_time_seconds', 'estimated_calories'), 'equipment_note',
        )}),
        ('Cover', {'fields': ('image', 'image_url', 'cover_preview')}),
        ('Publishing', {'fields': ('is_active',)}),
    )

    def get_changeform_initial_data(self, request):
        return {**super().get_changeform_initial_data(request), 'is_active': False}

    @admin.display(description='Cover preview')
    def cover_preview(self, obj):
        url = resolve_plan_image(obj)
        if url and url.startswith(('https://', 'http://', '/')) and not url.startswith('//'):
            return format_html('<img src="{}" alt="Plan cover" width="240" loading="lazy">', url)
        return '—'

    @admin.action(description='Publish selected plans', permissions=['change'])
    def publish_plans(self, request, queryset):
        for plan in queryset.filter(is_active=False):
            plan.is_active = True
            plan.save(update_fields=['is_active'])
            self.log_change(request, plan, 'Published workout plan')

    @admin.action(description='Unpublish selected plans', permissions=['change'])
    def unpublish_plans(self, request, queryset):
        for plan in queryset.filter(is_active=True):
            plan.is_active = False
            plan.save(update_fields=['is_active'])
            self.log_change(request, plan, 'Unpublished workout plan')


@admin.register(WorkoutPlanLog)
class WorkoutPlanLogAdmin(ModelAdmin):
    list_display = ['user', 'plan', 'calories_burned', 'logged_at']
    search_fields = ['user__email', 'plan__title']
    readonly_fields = ['logged_at']


@admin.register(EducationalContent)
class EducationalContentAdmin(CatalogAdmin):
    list_display = ['title', 'content_type', 'created_at']
    list_filter = ['content_type']
    search_fields = ['title', 'description']
    filter_horizontal = ['equipment']


class WorkoutSessionExerciseInline(TabularInline):
    model = WorkoutSessionExercise
    extra = 0
    ordering = ['order']


@admin.register(WorkoutSession)
class WorkoutSessionAdmin(ModelAdmin):
    list_display = ['user', 'title', 'status', 'started_at', 'completed_at', 'duration_seconds', 'calories_burned']
    list_filter = ['status', 'started_at']
    search_fields = ['user__email', 'title']
    inlines = [WorkoutSessionExerciseInline]
