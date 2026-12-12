from django.db import migrations


SUPPORT = {
    ('authentication', 'user'): ('view',),
    ('dashboard', 'supportticket'): ('view', 'change'),
}
CONTENT = {
    ('workout', model): ('view', 'add', 'change')
    for model in (
        'category', 'equipment', 'workout', 'workoutstep', 'workoutplan',
        'workoutplanday', 'workoutplanexercise', 'educationalcontent',
    )
}
# Staff may remove an exercise from a plan without deleting the exercise itself.
CONTENT['workout', 'workoutplanexercise'] += ('delete',)
CONTENT['workout', 'workoutstep'] += ('delete',)
BILLING = {
    ('dashboard', 'subscription'): ('view',),
    ('dashboard', 'usersubscription'): ('view',),
}


def install_roles(apps, schema_editor):
    db = schema_editor.connection.alias
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    ContentType = apps.get_model('contenttypes', 'ContentType')
    User = apps.get_model('authentication', 'User')

    def get_permission(app, model, codename, name):
        content_type, _ = ContentType.objects.using(db).get_or_create(app_label=app, model=model)
        permission, _ = Permission.objects.using(db).get_or_create(
            content_type=content_type, codename=codename, defaults={'name': name},
        )
        return permission

    groups = {
        'HYKX Support': SUPPORT,
        'HYKX Content': CONTENT,
        'HYKX Billing': BILLING,
        'HYKX Administrators': SUPPORT | CONTENT | BILLING | {
            ('dashboard', 'scanlog'): ('view',),
        },
    }
    for group_name, grants in groups.items():
        group, _ = Group.objects.using(db).get_or_create(name=group_name)
        for (app, model), actions in grants.items():
            model_name = apps.get_model(app, model)._meta.verbose_name_raw
            group.permissions.add(*(
                get_permission(app, model, f'{action}_{model}', f'Can {action} {model_name}')
                for action in actions
            ))

    # Preserve API access for existing staff without a team profile. New staff
    # receive only the permissions explicitly assigned by a superuser.
    legacy, _ = Group.objects.using(db).get_or_create(name='HYKX Legacy API')
    legacy.permissions.add(get_permission(
        'dashboard', 'appsettings', 'access_admin_api', 'Can access the administrative API',
    ))
    legacy.user_set.add(*User.objects.using(db).filter(
        is_staff=True, is_superuser=False, admin_profile__isnull=True,
    ).values_list('pk', flat=True))

    support = Group.objects.using(db).get(name='HYKX Support')
    support.user_set.add(*User.objects.using(db).filter(
        is_staff=True, admin_profile__is_active=True, admin_profile__role='support',
    ).values_list('pk', flat=True))


class Migration(migrations.Migration):
    dependencies = [
        ('dashboard', '0012_subscription_apple_monthly_product_id_and_more'),
        ('workout', '0017_category_image_url_equipment_image_url_and_more'),
        ('authentication', '0004_ensure_user_and_passwords'),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]
    operations = [
        migrations.AlterModelOptions(
            name='appsettings',
            options={
                'verbose_name': 'App Settings',
                'verbose_name_plural': 'App Settings',
                'permissions': [('access_admin_api', 'Can access the administrative API')],
            },
        ),
        migrations.RunPython(install_roles, migrations.RunPython.noop),
    ]
