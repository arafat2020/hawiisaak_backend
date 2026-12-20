from django.contrib import admin
from unfold.admin import ModelAdmin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin, UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from unfold.forms import AdminPasswordChangeForm
from django.urls import reverse
from django.utils.html import format_html
from django import forms
from .models import User, UserUnits, UserProfile, UserWorkoutProfile, is_raw_password


class UserChangeForm(forms.ModelForm):
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(render_value=False),
        required=False,
        help_text=(
            'Raw passwords are automatically hashed upon saving. '
            'Leave this field blank to keep the current password, '
            'or enter a new password to change it automatically. '
            'You can also use <a href="../password/">the password change form</a>.'
        ),
    )

    class Meta:
        model = User
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'gender' in self.fields:
            self.fields['gender'].required = False
        if 'password' in self.fields:
            self.fields['password'].required = False

    def clean_password(self):
        password = self.cleaned_data.get('password')
        if not password:
            return self.instance.password
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        password = self.cleaned_data.get('password')
        if is_raw_password(password):
            user.set_password(password)
        if commit:
            user.save()
        return user


class UserCreationForm(forms.ModelForm):
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput,
        required=True,
    )
    password_confirm = forms.CharField(
        label='Confirm Password',
        widget=forms.PasswordInput,
        required=False,
        help_text='Enter the same password as above to confirm.',
    )

    class Meta:
        model = User
        fields = ('email', 'username', 'gender', 'is_staff', 'is_active', 'is_verified')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'username' in self.fields:
            self.fields['username'].required = False

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get('password')
        p2 = cleaned_data.get('password_confirm')
        if p1 and p2 and p1 != p2:
            self.add_error('password_confirm', 'Passwords do not match.')

        if not cleaned_data.get('username') and cleaned_data.get('email'):
            base = cleaned_data['email'].split('@')[0]
            candidate = base
            counter = 1
            while User.objects.filter(username=candidate).exists():
                candidate = f"{base}{counter}"
                counter += 1
            cleaned_data['username'] = candidate
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    change_user_password_template = "admin/auth/user/change_password.html"
    list_display = ['email', 'username', 'get_role', 'is_verified', 'is_active', 'password_change_action', 'created_at']
    list_filter = ['is_staff', 'is_active', 'is_verified']
    ordering = ['-created_at']
    search_fields = ['email', 'username']
    filter_horizontal = ('groups',)
    actions = ['make_admin', 'make_user']

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Info', {'fields': ('username', 'gender', 'date_of_birth')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'is_verified', 'groups')}),
        ('Dates', {'fields': ('created_at',)}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'gender', 'password', 'password_confirm', 'is_staff', 'is_active', 'is_verified'),
        }),
    )
    readonly_fields = ['created_at']

    def get_queryset(self, request):
        users = super().get_queryset(request).prefetch_related('groups')
        if not request.user.is_superuser:
            return users.filter(is_staff=False, is_superuser=False)
        return users

    def get_list_display(self, request):
        if request.user.is_superuser:
            return super().get_list_display(request)
        return ('email', 'username', 'is_verified', 'is_active', 'created_at')

    def get_list_filter(self, request):
        if request.user.is_superuser:
            return super().get_list_filter(request)
        return ('is_active', 'is_verified')

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser:
            return super().get_fieldsets(request, obj)
        return ((None, {'fields': ('email', 'username', 'is_active', 'is_verified', 'created_at')}),)

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        context = dict(extra_context or {})
        if object_id is not None and self.has_view_permission(request):
            member = self.get_object(request, object_id)
            if member is not None and not member.is_staff and not member.is_superuser:
                context['member_overview'] = True
                context['membership'] = getattr(member, 'subscription', None)
                context['recent_workouts'] = member.workout_logs.select_related('workout')[:5]
                if request.user.has_perm('dashboard.view_supportticket'):
                    context['recent_tickets'] = member.tickets.all()[:5]
                if request.user.has_perm('dashboard.view_scanlog'):
                    context['recent_scans'] = member.scan_logs.all()[:5]
        return super().changeform_view(request, object_id, form_url, context)

    @admin.display(description='Role')
    def get_role(self, obj):
        if obj.is_superuser:
            return 'Superuser'
        if obj.is_staff:
            return ', '.join(group.name for group in obj.groups.all()) or 'Staff'
        return 'Member'

    @admin.display(description='Password')
    def password_change_action(self, obj):
        url = reverse('admin:auth_user_password_change', args=[obj.pk])
        return format_html(
            '<a class="button" style="padding: 3px 10px; font-size: 11px; white-space: nowrap; background: #417690; color: #fff; border-radius: 4px; text-decoration: none;" href="{}">Change Password</a>',
            url
        )

    def save_model(self, request, obj, form, change):
        raw_password = form.cleaned_data.get('password')
        if is_raw_password(raw_password):
            obj.set_password(raw_password)
        super().save_model(request, obj, form, change)

    @admin.action(description='Grant staff sign-in', permissions=['change'])
    def make_admin(self, request, queryset):
        for user in queryset.exclude(is_staff=True):
            user.is_staff = True
            user.save(update_fields=['is_staff'])
            self.log_change(request, user, 'Granted staff sign-in')

    @admin.action(description='Revoke staff sign-in', permissions=['change'])
    def make_user(self, request, queryset):
        for user in queryset.filter(is_staff=True, is_superuser=False):
            user.is_staff = False
            user.save(update_fields=['is_staff'])
            self.log_change(request, user, 'Revoked staff sign-in')


admin.site.unregister(Group)


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(UserUnits)
class UserUnitsAdmin(ModelAdmin):
    list_display = ['user', 'weight', 'distance', 'body_measurements']


@admin.register(UserProfile)
class UserProfileAdmin(ModelAdmin):
    list_display = ['user', 'name', 'is_private']


@admin.register(UserWorkoutProfile)
class UserWorkoutProfileAdmin(ModelAdmin):
    list_display = ['user', 'goal', 'level', 'location', 'workout_days', 'session_duration']
