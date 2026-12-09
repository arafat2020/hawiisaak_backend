from django.db import migrations


def seed_exact_hykx_plans(apps, schema_editor):
    Subscription = apps.get_model('dashboard', 'Subscription')

    benefits = [
        'Unlimited routines',
        '100+ machines',
        'Details instruction, tips',
        'Advanced progress tracking',
        'Advanced analytics',
    ]

    # Deactivate or delete old test plans if any exist
    Subscription.objects.exclude(title='HYKX').update(is_active=False)

    # Ensure single authoritative plan for HYKX with Pro Monthly ($4.99) & Pro Yearly ($24.99)
    sub, _ = Subscription.objects.update_or_create(
        title='HYKX',
        defaults={
            'tier_badge': 'Pro',
            'cta_label': 'Subscribe to Yearly plan',
            'subtitle': 'Get full access to HYKX',
            'benefits': benefits,
            'monthly_price': 4.99,
            'monthly_billing_note': '$4.99 billed monthly',
            'monthly_save_badge': '',
            'yearly_price': 24.99,
            'yearly_cadence_label': 'Yearly',
            'yearly_billing_note': '$24.99 billed yearly',
            'yearly_save_badge': 'Save 58%',
            'google_monthly_product_id': 'hykx_pro_monthly',
            'google_yearly_product_id': 'hykx_pro_yearly',
            'is_active': True,
        }
    )


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('dashboard', '0009_subscription_google_monthly_product_id_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_exact_hykx_plans, reverse_func),
    ]

