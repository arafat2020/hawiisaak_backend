from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def sync_existing_admin_roles(apps, schema_editor):
    user_app, user_model = settings.AUTH_USER_MODEL.split('.')
    User = apps.get_model(user_app, user_model)
    AdminTeamMember = apps.get_model('dashboard', 'AdminTeamMember')
    AdminNotification = apps.get_model('dashboard', 'AdminNotification')
    AdminNotificationReceipt = apps.get_model('dashboard', 'AdminNotificationReceipt')

    for user in User.objects.filter(is_staff=True):
        member, _ = AdminTeamMember.objects.get_or_create(
            user_id=user.pk,
            defaults={
                'role': 'superadmin' if user.is_superuser else 'admin',
                'is_active': True,
            },
        )
        updates = []
        if user.is_superuser and member.role != 'superadmin':
            member.role = 'superadmin'
            updates.append('role')
        if not member.is_active:
            member.is_active = True
            updates.append('is_active')
        if updates:
            member.save(update_fields=updates)

    active_admin_ids = list(
        User.objects.filter(is_staff=True, is_active=True).values_list('id', flat=True)
    )
    receipts = []
    for notification in AdminNotification.objects.all().iterator():
        recipient_ids = [notification.recipient_id] if notification.recipient_id else active_admin_ids
        receipts.extend([
            AdminNotificationReceipt(
                notification_id=notification.id,
                user_id=user_id,
                is_read=notification.is_read,
                read_at=notification.read_at,
            )
            for user_id in recipient_ids
        ])
    AdminNotificationReceipt.objects.bulk_create(receipts, ignore_conflicts=True)


class Migration(migrations.Migration):

    dependencies = [
        ('dashboard', '0007_seed_demo_user_notifications'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='supportticket',
            name='message',
            field=models.TextField(blank=True),
        ),
        migrations.CreateModel(
            name='AdminNotificationReceipt',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('is_read', models.BooleanField(default=False)),
                ('read_at', models.DateTimeField(blank=True, null=True)),
                ('dismissed_at', models.DateTimeField(blank=True, null=True)),
                ('notification', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='receipts', to='dashboard.adminnotification')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='admin_notification_receipts', to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddConstraint(
            model_name='adminnotificationreceipt',
            constraint=models.UniqueConstraint(fields=('notification', 'user'), name='unique_admin_notification_receipt'),
        ),
        migrations.AddIndex(
            model_name='adminnotificationreceipt',
            index=models.Index(fields=['user', 'is_read', 'dismissed_at'], name='dashboard_a_user_id_bdd8e0_idx'),
        ),
        migrations.RunPython(sync_existing_admin_roles, migrations.RunPython.noop),
    ]
