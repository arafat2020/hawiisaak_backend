from django.db import migrations


def seed_demo_notifications(apps, schema_editor):
    UserNotification = apps.get_model('dashboard', 'UserNotification')

    demo_items = [
        {
            'title': '20% off',
            'message': 'You will get flat 20% off next 3 months.',
            'notification_type': 'offer',
            'metadata': {'discount_percent': 20, 'duration_months': 3},
        },
        {
            'title': 'MoneyBack',
            'message': 'You will get flat 20% off next 3 months.',
            'notification_type': 'offer',
            'metadata': {'guarantee': '30_days'},
        },
        {
            'title': 'Offer! Offer!',
            'message': 'You will get flat 20% off next 3 months.',
            'notification_type': 'offer',
            'metadata': {'promo_code': 'PROMO20'},
        },
    ]

    for item in demo_items:
        UserNotification.objects.get_or_create(
            title=item['title'],
            user=None,
            defaults=item
        )


def reverse_func(apps, schema_editor):
    UserNotification = apps.get_model('dashboard', 'UserNotification')
    UserNotification.objects.filter(
        title__in=['20% off', 'MoneyBack', 'Offer! Offer!'],
        user__isnull=True
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('dashboard', '0006_usernotification'),
    ]

    operations = [
        migrations.RunPython(seed_demo_notifications, reverse_func),
    ]
