from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.urls import reverse
from django.utils.html import format_html
from django import forms
from .models import User, OTPCode, UserUnits, UserProfile, UserWorkoutProfile, is_raw_password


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
class UserAdmin(BaseUserAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_user_password_template = "admin/auth/user/change_password.html"
    list_display = ['email', 'username', 'get_role', 'is_verified', 'is_active', 'password_change_action', 'created_at']
    list_filter = ['is_staff', 'is_active', 'is_verified']
    ordering = ['-created_at']
    search_fields = ['email', 'username']
    filter_horizontal = ()
    actions = ['make_admin', 'make_user']

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Info', {'fields': ('username', 'gender', 'date_of_birth')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'is_verified')}),
        ('Dates', {'fields': ('created_at',)}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'gender', 'password', 'password_confirm', 'is_staff', 'is_active', 'is_verified'),
        }),
    )
    readonly_fields = ['created_at']

    @admin.display(description='Role')
    def get_role(self, obj):
        return 'Admin' if obj.is_staff else 'User'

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

    @admin.action(description='Set selected users → Admin')
    def make_admin(self, request, queryset):
        queryset.update(is_staff=True)

    @admin.action(description='Set selected users → User')
    def make_user(self, request, queryset):
        queryset.update(is_staff=False)


@admin.register(OTPCode)
class OTPCodeAdmin(admin.ModelAdmin):
    list_display = ['user', 'purpose', 'is_used', 'created_at']


@admin.register(UserUnits)
class UserUnitsAdmin(admin.ModelAdmin):
    list_display = ['user', 'weight', 'distance', 'body_measurements']


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'name', 'is_private']


@admin.register(UserWorkoutProfile)
class UserWorkoutProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'goal', 'level', 'location', 'workout_days', 'session_duration']
