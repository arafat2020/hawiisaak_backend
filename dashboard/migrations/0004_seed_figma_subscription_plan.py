from django.db import migrations


def seed_figma_subscription(apps, schema_editor):
    Subscription = apps.get_model('dashboard', 'Subscription')

    # Seed the exact HYKX Pro subscription plan matching Figma Screens 3 & 4
    sub, created = Subscription.objects.update_or_create(
        title='HYKX',
        defaults={
            'tier_badge': 'Pro',
            'cta_label': 'Subscribe to Yearly plan',
            'subtitle': 'Get full access to HYKX',
            'benefits': [
                'Unlimited Routines',
                '100+ machines',
                'Details instruction, tips',
                'Advanced progress tracking',
                'Advanced analytics',
            ],
            'monthly_price': 4.99,
            'monthly_billing_note': 'Billed monthly',
            'monthly_save_badge': 'Save 10%',
            'yearly_price': 24.99,
            'yearly_cadence_label': 'Yearly',
            'yearly_billing_note': 'Billed Yearly',
            'yearly_save_badge': 'Save 35%',
            'is_active': True,
        }
    )


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('dashboard', '0003_subscription_stripe_monthly_price_id_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_figma_subscription, reverse_func),
    ]
