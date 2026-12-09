from django.db import migrations
from django.contrib.auth.hashers import make_password


def fix_passwords(apps, schema_editor):
    User = apps.get_model('authentication', 'User')

    # 1. Update/Ensure admin@gmail.com has StrongPass123 properly hashed
    admin = User.objects.filter(email='admin@gmail.com').first()
    if admin:
        admin.password = make_password('StrongPass123')
        admin.is_staff = True
        admin.is_superuser = True
        admin.is_active = True
        admin.is_verified = True
        admin.save(update_fields=['password', 'is_staff', 'is_superuser', 'is_active', 'is_verified'])

    # 2. Check and re-hash any other passwords stored in plaintext
    for user in User.objects.all():
        if user.password and not (
            user.password.startswith('pbkdf2_')
            or user.password.startswith('argon2')
            or user.password.startswith('bcrypt')
        ):
            user.password = make_password(user.password)
            user.save(update_fields=['password'])


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('authentication', '0002_userworkoutprofile'),
    ]

    operations = [
        migrations.RunPython(fix_passwords, reverse_func),
    ]

