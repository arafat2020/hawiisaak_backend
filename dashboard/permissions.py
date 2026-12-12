from rest_framework.permissions import BasePermission


def can_access_admin_api(user):
    if not (user.is_authenticated and user.is_active and user.is_staff):
        return False
    if user.is_superuser:
        return True
    profile = getattr(user, 'admin_profile', None)
    if profile is not None:
        return profile.is_active and profile.role in {'admin', 'superadmin'}
    return user.has_perm('dashboard.access_admin_api')


class CanAccessAdminAPI(BasePermission):
    def has_permission(self, request, view):
        return can_access_admin_api(request.user)
