from django.urls import reverse

from .models import ScanLog, SupportTicket, UserSubscription


def overview(request, context):
    cards = []
    if request.user.has_perm('dashboard.view_supportticket'):
        url = reverse('admin:dashboard_supportticket_changelist')
        for status, title in [('open', 'Open tickets'), ('pending', 'Pending tickets')]:
            cards.append({
                'title': title,
                'count': SupportTicket.objects.filter(status=status).count(),
                'url': f'{url}?status__exact={status}',
            })
    if request.user.has_perm('dashboard.view_scanlog'):
        cards.append({
            'title': 'Failed scans',
            'count': ScanLog.objects.filter(result='failed').count(),
            'url': reverse('admin:dashboard_scanlog_changelist') + '?result__exact=failed',
        })
    if request.user.has_perm('dashboard.view_usersubscription'):
        cards.append({
            'title': 'Past-due subscriptions',
            'count': UserSubscription.objects.filter(status='past_due').count(),
            'url': reverse('admin:dashboard_usersubscription_changelist') + '?status__exact=past_due',
        })
    context['operation_cards'] = cards
    return context
