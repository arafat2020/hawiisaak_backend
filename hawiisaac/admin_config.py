from django.urls import reverse_lazy


def navigation_item(title, icon, model, permission=None):
    app, name = model.split('.')
    codename = permission or f'{app}.view_{name}'
    return {
        'title': title,
        'icon': icon,
        'link': reverse_lazy(f'admin:{app}_{name}_changelist'),
        'permission': lambda request: request.user.has_perm(codename),
    }


UNFOLD = {
    'SITE_TITLE': 'HYKX Admin',
    'SITE_HEADER': 'HYKX',
    'SITE_SUBHEADER': 'Operations',
    'SITE_SYMBOL': 'fitness_center',
    'SHOW_VIEW_ON_SITE': False,
    'SHOW_BACK_BUTTON': True,
    'DASHBOARD_CALLBACK': 'dashboard.admin_overview.overview',
    'SIDEBAR': {
        'show_all_applications': True,
        'navigation': [
            {'items': [
                {'title': 'Overview', 'icon': 'dashboard', 'link': reverse_lazy('admin:index')},
                navigation_item('Members', 'group', 'authentication.user'),
                navigation_item('Support queue', 'support_agent', 'dashboard.supportticket'),
            ]},
            {'title': 'Workout content', 'items': [
                navigation_item('Workout plans', 'calendar_month', 'workout.workoutplan'),
                navigation_item('Exercises', 'fitness_center', 'workout.workout'),
                navigation_item('Equipment', 'exercise', 'workout.equipment'),
            ]},
            {'title': 'Operations', 'items': [
                navigation_item('Subscriptions', 'receipt_long', 'dashboard.usersubscription'),
                navigation_item('Scan review', 'document_scanner', 'dashboard.scanlog'),
                navigation_item('Staff roles', 'manage_accounts', 'auth.group'),
            ]},
        ],
    },
}
