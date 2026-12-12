from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from dashboard.views import SupportTicketCreateView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('authentication.urls')),
    path('api/', include('workout.urls')),
    path('api/subscriptions/', include('dashboard.subscription_urls')),
    path('api/notifications/', include('dashboard.user_notification_urls')),
    path('api/support/', SupportTicketCreateView.as_view(), name='support-ticket-create'),
    path('api/admin-panel/', include('dashboard.urls')),
    path('account/', include('allauth.urls')),

    # Swagger
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT) + static('/assets/', document_root=settings.BASE_DIR / 'assets')
