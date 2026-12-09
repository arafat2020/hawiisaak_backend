from django.db import migrations
from django.contrib.auth.hashers import make_password, identify_hasher, UNUSABLE_PASSWORD_PREFIX


def is_raw(password):
    if not password or not isinstance(password, str):
        return False
    if password.startswith(UNUSABLE_PASSWORD_PREFIX):
        return False
    try:
        identify_hasher(password)
        return False
    except (ValueError, TypeError):
        return True


def ensure_user_and_passwords(apps, schema_editor):
    User = apps.get_model('authentication', 'User')

    # 1. Ensure user@gmail.com exists with password 'StrongPass123'
    user = User.objects.filter(email__iexact='user@gmail.com').first()
    if user:
        user.password = make_password('StrongPass123')
        user.is_active = True
        user.is_verified = True
        if not user.username:
            user.username = 'user'
        user.save(update_fields=['password', 'is_active', 'is_verified', 'username'])
    else:
        username = 'user'
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"user{counter}"
            counter += 1

        User.objects.create(
            email='user@gmail.com',
            username=username,
            password=make_password('StrongPass123'),
            is_active=True,
            is_verified=True,
        )

    # 2. Check and re-hash any other passwords stored in plaintext
    for u in User.objects.all():
        if is_raw(u.password):
            u.password = make_password(u.password)
            u.save(update_fields=['password'])


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('authentication', '0003_fix_admin_and_unhashed_passwords'),
    ]

    operations = [
        migrations.RunPython(ensure_user_and_passwords, reverse_func),
    ]

