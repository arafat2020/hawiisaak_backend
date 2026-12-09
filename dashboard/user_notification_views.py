from django.utils import timezone
from django.db.models import Q
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, OpenApiResponse

from .models import UserNotification
from .serializers import UserNotificationSerializer


class UserNotificationListView(APIView):
    """
    GET /api/notifications/
    Fetch user notifications (specific to user + global broadcasts).
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserNotificationSerializer(many=True)})
    def get(self, request):
        user = request.user
        notifications = UserNotification.objects.filter(
            Q(user=user) | Q(user__isnull=True)
        ).order_by('-created_at')

        return Response(UserNotificationSerializer(notifications, many=True).data, status=status.HTTP_200_OK)


class UserNotificationMarkReadView(APIView):
    """
    PATCH /api/notifications/<pk>/mark-read/
    Mark a single notification as read.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiResponse(description='Notification marked as read.')})
    def patch(self, request, pk):
        try:
            notification = UserNotification.objects.get(
                Q(pk=pk) & (Q(user=request.user) | Q(user__isnull=True))
            )
        except UserNotification.DoesNotExist:
            return Response({'detail': 'Notification not found.'}, status=status.HTTP_404_NOT_FOUND)

        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=['is_read', 'read_at'])

        return Response({
            'success': True,
            'message': 'Notification marked as read.',
            'notification': UserNotificationSerializer(notification).data
        }, status=status.HTTP_200_OK)

    def post(self, request, pk):
        return self.patch(request, pk)


class UserNotificationMarkAllReadView(APIView):
    """
    POST /api/notifications/mark-all-read/
    Mark all notifications for the authenticated user as read.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiResponse(description='All notifications marked as read.')})
    def post(self, request):
        now = timezone.now()
        updated_count = UserNotification.objects.filter(
            Q(user=request.user) | Q(user__isnull=True),
            is_read=False
        ).update(is_read=True, read_at=now)

        return Response({
            'success': True,
            'updated_count': updated_count,
            'message': 'All notifications marked as read.'
        }, status=status.HTTP_200_OK)


class UserNotificationUnreadCountView(APIView):
    """
    GET /api/notifications/unread-count/
    Get count of unread notifications for badge counter.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = UserNotification.objects.filter(
            Q(user=request.user) | Q(user__isnull=True),
            is_read=False
        ).count()
        return Response({'unread_count': count}, status=status.HTTP_200_OK)
