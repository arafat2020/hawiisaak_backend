from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from hawiisaac.media_views import range_serve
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

    # Local assets & exercise dataset media (works with DEBUG=True or False)
    re_path(r'^assets/(?P<path>.*)$', range_serve, {'document_root': settings.BASE_DIR / 'assets'}),
    re_path(r'^dataset-media/(?P<path>.*)$', range_serve, {'document_root': settings.BASE_DIR / 'resources' / 'exercises-dataset-main'}),
    re_path(r'^vital-media/(?P<path>.*)$', range_serve, {'document_root': settings.BASE_DIR / 'resources' / 'vitalanimations_4k'}),
    re_path(r'^media/(?P<path>.*)$', range_serve, {'document_root': settings.MEDIA_ROOT}),
]
