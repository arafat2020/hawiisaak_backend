from datetime import timedelta
import uuid

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema, OpenApiParameter
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from .permissions import CanAccessAdminAPI
from rest_framework.response import Response
from rest_framework.views import APIView

from workout.models import Equipment, Workout, WorkoutLog, WorkoutPlanLog
from .models import (
    ScanLog, SupportTicket, Subscription, AppSettings, AdminTeamMember,
    AdminNotificationReceipt,
)
from .serializers import (
    AdminDashboardSerializer, AdminUserSerializer, AdminEquipmentSerializer,
    AdminWorkoutSerializer, ScanVolumeSerializer, ScanLogSerializer,
    SupportTicketSerializer, SubscriptionSerializer,
    AppSettingsSerializer, AdminTeamMemberSerializer, AdminNotificationSerializer,
)
from .services import create_admin_notification, ensure_admin_notification_receipts

User = get_user_model()


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


# ─── Admin Dashboard ──────────────────────────────────────────────────────────

class AdminDashboardView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(responses={200: AdminDashboardSerializer})
    def get(self, request):
        now = timezone.now()
        week_ago = now - timedelta(days=7)
        thirty_days_ago = now - timedelta(days=30)

        # Stats
        total_members = User.objects.filter(is_staff=False).count()
        scans_this_week = ScanLog.objects.filter(scanned_at__gte=week_ago).count()
        workouts_logged = (
            WorkoutLog.objects.filter(logged_at__gte=week_ago).count()
            + WorkoutPlanLog.objects.filter(logged_at__gte=week_ago).count()
        )
        open_support = SupportTicket.objects.filter(status='open').count()

        # Scans by category
        scans_by_cat = (
            ScanLog.objects
            .filter(scanned_at__gte=thirty_days_ago)
            .values('equipment__category__name')
            .annotate(count=Count('id'))
            .order_by('-count')[:7]
        )
        scans_by_category = [
            {'category': s['equipment__category__name'] or 'Unknown', 'count': s['count']}
            for s in scans_by_cat
        ]

        # Scans vs workouts — last 30 days
        scan_data, workout_data = [], []
        for i in range(1, 31):
            day_start = thirty_days_ago + timedelta(days=i - 1)
            day_end = thirty_days_ago + timedelta(days=i)
            scan_data.append({
                'day': i,
                'value': ScanLog.objects.filter(scanned_at__gte=day_start, scanned_at__lt=day_end).count()
            })
            workout_data.append({
                'day': i,
                'value': (
                    WorkoutLog.objects.filter(logged_at__gte=day_start, logged_at__lt=day_end).count()
                    + WorkoutPlanLog.objects.filter(logged_at__gte=day_start, logged_at__lt=day_end).count()
                )
            })

        # Recent activity — last 10 scan logs
        recent_scans = ScanLog.objects.select_related('user').order_by('-scanned_at')[:10]
        recent_activity = [
            {
                'member': s.user.username if s.user else 'Unknown',
                'action': 'Equipment Scan',
                'details': f"{s.equipment_matched or 'Unknown'} — {s.result}",
                'time': s.scanned_at,
            }
            for s in recent_scans
        ]
        recent_activity.extend([
            {
                'member': log.user.username,
                'action': 'Workout Logged',
                'details': log.workout.title,
                'time': log.logged_at,
            }
            for log in WorkoutLog.objects.select_related('user', 'workout').order_by('-logged_at')[:10]
        ])
        recent_activity.extend([
            {
                'member': log.user.username,
                'action': 'Workout Plan Logged',
                'details': log.plan.title,
                'time': log.logged_at,
            }
            for log in WorkoutPlanLog.objects.select_related('user', 'plan').order_by('-logged_at')[:10]
        ])
        recent_activity.extend([
            {
                'member': ticket.member.username if ticket.member else 'Unknown',
                'action': 'Support Request',
                'details': ticket.subject,
                'time': ticket.created_at,
            }
            for ticket in SupportTicket.objects.select_related('member').order_by('-created_at')[:10]
        ])
        recent_activity = sorted(recent_activity, key=lambda item: item['time'], reverse=True)[:10]

        data = {
            'total_members': total_members,
            'equipment_scans_this_week': scans_this_week,
            'workouts_logged': workouts_logged,
            'open_support_requests': open_support,
            'scans_by_category': scans_by_category,
            'scans_vs_workouts': {'scans': scan_data, 'workouts': workout_data},
            'recent_activity': recent_activity,
        }
        return Response(AdminDashboardSerializer(data).data)


# ─── Users ────────────────────────────────────────────────────────────────────

class AdminUserListView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(
        parameters=[
            OpenApiParameter('search', str, description='Search by username or email'),
            OpenApiParameter('status', str, description='active / inactive / new / unverified'),
        ],
        responses={200: AdminUserSerializer(many=True)}
    )
    def get(self, request):
        qs = User.objects.filter(is_staff=False).select_related('subscription__plan').order_by('-created_at')

        search = request.query_params.get('search')
        user_status = request.query_params.get('status')

        if search:
            qs = qs.filter(Q(username__icontains=search) | Q(email__icontains=search))

        if user_status == 'active':
            qs = qs.filter(is_active=True, is_verified=True)
        elif user_status == 'inactive':
            qs = qs.filter(is_active=False, is_verified=True)
        elif user_status == 'unverified':
            qs = qs.filter(is_verified=False)
        elif user_status == 'new':
            week_ago = timezone.now() - timedelta(days=7)
            qs = qs.filter(created_at__gte=week_ago)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = []
        for user in page:
            last_scan = ScanLog.objects.filter(user=user).order_by('-scanned_at').first()
            workout_count = (
                WorkoutLog.objects.filter(user=user).count()
                + WorkoutPlanLog.objects.filter(user=user).count()
            )

            if not user.is_verified:
                u_status = 'unverified'
            elif not user.is_active:
                u_status = 'inactive'
            elif (timezone.now() - user.created_at).days <= 7:
                u_status = 'new'
            else:
                u_status = 'active'

            subscription = getattr(user, 'subscription', None)
            plan = 'free'
            if subscription and subscription.is_valid and subscription.plan:
                plan = subscription.plan.title

            results.append({
                'id': user.id,
                'member': user.username,
                'email': user.email,
                'joined_date': user.created_at,
                'plan': plan,
                'last_scan_time': last_scan.scanned_at if last_scan else None,
                'workouts': workout_count,
                'status': u_status,
            })

        return paginator.get_paginated_response(AdminUserSerializer(results, many=True).data)


# ─── Equipment ────────────────────────────────────────────────────────────────

class AdminEquipmentListView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(
        parameters=[
            OpenApiParameter('search', str, description='Search by equipment name'),
            OpenApiParameter('category', str, description='Filter by category name'),
        ],
        responses={200: AdminEquipmentSerializer(many=True)}
    )
    def get(self, request):
        qs = Equipment.objects.select_related('category').order_by('-created_at')

        search = request.query_params.get('search')
        category = request.query_params.get('category')

        if search:
            qs = qs.filter(title__icontains=search)
        if category:
            qs = qs.filter(category__name__icontains=category)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = []
        for equipment in page:
            scan_count = equipment.scan_logs.count()
            matched_count = equipment.scan_logs.filter(
                result__in=['matched', 'fallback_match', 'manually_selected']
            ).count()
            results.append({
                'id': equipment.id,
                'equipment_name': equipment.title,
                'category': equipment.category.name if equipment.category else None,
                'exercises': equipment.workouts.count(),
                'scan_volume': scan_count,
                'match_accuracy': round((matched_count / scan_count) * 100, 2) if scan_count else 0,
            })

        return paginator.get_paginated_response(AdminEquipmentSerializer(results, many=True).data)


# ─── Workouts & Exercises ─────────────────────────────────────────────────────

class AdminWorkoutListView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(
        parameters=[
            OpenApiParameter('search', str, description='Search by workout title'),
            OpenApiParameter('level', str, description='beginner / intermediate / hard'),
            OpenApiParameter('state', str, description='published / unpublished'),
        ],
        responses={200: AdminWorkoutSerializer(many=True)}
    )
    def get(self, request):
        qs = Workout.objects.prefetch_related('equipment').order_by('-created_at')

        search = request.query_params.get('search')
        level = request.query_params.get('level')
        state = request.query_params.get('state')

        if search:
            qs = qs.filter(title__icontains=search)
        if level:
            qs = qs.filter(level=level)
        if state == 'published':
            qs = qs.filter(is_active=True)
        elif state == 'unpublished':
            qs = qs.filter(is_active=False)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = [
            {
                'id': w.id,
                'workout': w.title,
                'linked_equipment': list(w.equipment.values_list('title', flat=True)),
                'duration': w.duration_minutes,
                'level': w.level,
                'completions': w.logs.count(),
                'state': 'published' if w.is_active else 'unpublished',
            }
            for w in page
        ]

        return paginator.get_paginated_response(AdminWorkoutSerializer(results, many=True).data)


# ─── Scan Activity ────────────────────────────────────────────────────────────

class AdminScanVolumeView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(responses={200: ScanVolumeSerializer})
    def get(self, request):
        thirty_days_ago = timezone.now() - timedelta(days=30)
        scan_data = []
        for i in range(1, 31):
            day_start = thirty_days_ago + timedelta(days=i - 1)
            day_end = thirty_days_ago + timedelta(days=i)
            scan_data.append({
                'day': i,
                'value': ScanLog.objects.filter(scanned_at__gte=day_start, scanned_at__lt=day_end).count()
            })
        return Response(ScanVolumeSerializer({'scans': scan_data}).data)


class AdminScanLogListView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(
        parameters=[
            OpenApiParameter('search', str, description='Search by member or equipment'),
            OpenApiParameter('result', str, description='matched / low_confidence / failed'),
        ],
        responses={200: ScanLogSerializer(many=True)}
    )
    def get(self, request):
        qs = ScanLog.objects.select_related('user').order_by('-scanned_at')

        search = request.query_params.get('search')
        result = request.query_params.get('result')

        if search:
            qs = qs.filter(
                Q(user__username__icontains=search) | Q(equipment_matched__icontains=search)
            )
        if result:
            qs = qs.filter(result=result)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(ScanLogSerializer(page, many=True).data)


# ─── Support Tickets ──────────────────────────────────────────────────────────

class SupportTicketCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=SupportTicketSerializer, responses={201: SupportTicketSerializer})
    def post(self, request):
        serializer = SupportTicketSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = serializer.save(
            member=request.user,
            ticket_number=f"SUP-{uuid.uuid4().hex[:12].upper()}",
            status='open',
        )
        create_admin_notification(
            'support_ticket_created',
            'New support request',
            f'{request.user.username} submitted: {ticket.subject}',
            link='/support',
            metadata={'ticket_id': ticket.id, 'ticket_number': ticket.ticket_number},
            dedupe_key=f'support-ticket:{ticket.id}',
        )
        return Response(SupportTicketSerializer(ticket).data, status=status.HTTP_201_CREATED)


class SupportTicketListView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(
        parameters=[
            OpenApiParameter('search', str, description='Search by subject or member'),
            OpenApiParameter('status', str, description='open / pending / resolved'),
            OpenApiParameter('priority', str, description='high / medium / low'),
        ],
        responses={200: SupportTicketSerializer(many=True)}
    )
    def get(self, request):
        qs = SupportTicket.objects.select_related('member').order_by('-updated_at')

        search = request.query_params.get('search')
        ticket_status = request.query_params.get('status')
        priority = request.query_params.get('priority')

        if search:
            qs = qs.filter(
                Q(subject__icontains=search) | Q(member__username__icontains=search)
            )
        if ticket_status:
            qs = qs.filter(status=ticket_status)
        if priority:
            qs = qs.filter(priority=priority)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(SupportTicketSerializer(page, many=True).data)


class SupportTicketDetailView(APIView):
    permission_classes = [CanAccessAdminAPI]

    def get_object(self, pk):
        try:
            return SupportTicket.objects.get(pk=pk)
        except SupportTicket.DoesNotExist:
            return None

    @extend_schema(request=SupportTicketSerializer, responses={200: SupportTicketSerializer})
    def patch(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = SupportTicketSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ─── Subscription ─────────────────────────────────────────────────────────────

class SubscriptionListCreateView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(responses={200: SubscriptionSerializer(many=True)})
    def get(self, request):
        return Response(SubscriptionSerializer(Subscription.objects.all(), many=True).data)

    @extend_schema(request=SubscriptionSerializer, responses={201: SubscriptionSerializer})
    def post(self, request):
        serializer = SubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class SubscriptionDetailView(APIView):
    permission_classes = [CanAccessAdminAPI]

    def get_object(self, pk):
        try:
            return Subscription.objects.get(pk=pk)
        except Subscription.DoesNotExist:
            return None

    @extend_schema(request=SubscriptionSerializer, responses={200: SubscriptionSerializer})
    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = SubscriptionSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        if obj.user_subscriptions.exists():
            return Response(
                {'detail': 'This plan is assigned to members and cannot be deleted.'},
                status=status.HTTP_409_CONFLICT,
            )
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─── App Settings ─────────────────────────────────────────────────────────────

class AppSettingsView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(responses={200: AppSettingsSerializer})
    def get(self, request):
        settings_obj, _ = AppSettings.objects.get_or_create(pk=1)
        return Response(AppSettingsSerializer(settings_obj).data)

    @extend_schema(request=AppSettingsSerializer, responses={200: AppSettingsSerializer})
    def patch(self, request):
        settings_obj, _ = AppSettings.objects.get_or_create(pk=1)
        serializer = AppSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ─── Admin Team ───────────────────────────────────────────────────────────────

def can_manage_admin_team(user):
    if user.is_superuser:
        return True
    profile = getattr(user, 'admin_profile', None)
    if not profile or not profile.is_active:
        return False
    if profile.role == 'superadmin':
        return True
    return (
        profile.role == 'admin'
        and not AdminTeamMember.objects.filter(role='superadmin', is_active=True).exists()
    )


def is_last_active_superadmin(member, next_role=None, next_is_active=None):
    if member.role != 'superadmin' or not member.is_active:
        return False
    stays_superadmin = (next_role is None or next_role == 'superadmin') and (
        next_is_active is None or next_is_active
    )
    if stays_superadmin:
        return False
    return AdminTeamMember.objects.filter(role='superadmin', is_active=True).count() == 1


class AdminTeamListView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(responses={200: AdminTeamMemberSerializer(many=True)})
    def get(self, request):
        members = AdminTeamMember.objects.select_related('user').all()
        return Response(AdminTeamMemberSerializer(members, many=True).data)

    @extend_schema(request=AdminTeamMemberSerializer, responses={201: AdminTeamMemberSerializer})
    def post(self, request):
        if not can_manage_admin_team(request.user):
            return Response({'detail': 'Only a super admin can manage the admin team.'}, status=status.HTTP_403_FORBIDDEN)
        serializer = AdminTeamMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class AdminTeamDetailView(APIView):
    permission_classes = [CanAccessAdminAPI]

    def get_object(self, pk):
        try:
            return AdminTeamMember.objects.get(pk=pk)
        except AdminTeamMember.DoesNotExist:
            return None

    @extend_schema(request=AdminTeamMemberSerializer, responses={200: AdminTeamMemberSerializer})
    def patch(self, request, pk):
        if not can_manage_admin_team(request.user):
            return Response({'detail': 'Only a super admin can manage the admin team.'}, status=status.HTTP_403_FORBIDDEN)
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        next_role = request.data.get('role')
        next_is_active = request.data.get('is_active')
        if isinstance(next_is_active, str):
            next_is_active = next_is_active.lower() in ['true', '1']
        if obj.user_id == request.user.id and next_is_active is False:
            return Response({'detail': 'You cannot deactivate your own admin account.'}, status=status.HTTP_400_BAD_REQUEST)
        if is_last_active_superadmin(obj, next_role, next_is_active):
            return Response({'detail': 'At least one active super admin is required.'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = AdminTeamMemberSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        if not can_manage_admin_team(request.user):
            return Response({'detail': 'Only a super admin can manage the admin team.'}, status=status.HTTP_403_FORBIDDEN)
        obj = self.get_object(pk)
        if not obj:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        if obj.user_id == request.user.id:
            return Response({'detail': 'You cannot remove your own admin account.'}, status=status.HTTP_400_BAD_REQUEST)
        if is_last_active_superadmin(obj, next_is_active=False):
            return Response({'detail': 'At least one active super admin is required.'}, status=status.HTTP_400_BAD_REQUEST)
        obj.user.is_staff = False
        obj.user.save(update_fields=['is_staff'])
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─── Admin Notifications ──────────────────────────────────────────────────────

class AdminNotificationListView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(
        parameters=[
            OpenApiParameter('is_read', str, description='true or false'),
            OpenApiParameter('type', str, description='notification_type filter'),
        ],
        responses={200: AdminNotificationSerializer(many=True)}
    )
    def get(self, request):
        ensure_admin_notification_receipts(request.user)
        qs = AdminNotificationReceipt.objects.select_related('notification').filter(
            user=request.user,
            dismissed_at__isnull=True,
        ).order_by('-notification__created_at')
        is_read = request.query_params.get('is_read')
        ntype = request.query_params.get('type')

        if is_read is not None:
            if is_read.lower() in ['true', '1']:
                qs = qs.filter(is_read=True)
            elif is_read.lower() in ['false', '0']:
                qs = qs.filter(is_read=False)

        if ntype:
            qs = qs.filter(notification__notification_type=ntype)

        unread_count = AdminNotificationReceipt.objects.filter(
            user=request.user,
            is_read=False,
            dismissed_at__isnull=True,
        ).count()

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = AdminNotificationSerializer(page, many=True)
        resp = paginator.get_paginated_response(serializer.data)
        resp.data['unread_count'] = unread_count
        return resp


class AdminNotificationMarkReadView(APIView):
    permission_classes = [CanAccessAdminAPI]

    @extend_schema(responses={200: AdminNotificationSerializer})
    def patch(self, request, pk):
        ensure_admin_notification_receipts(request.user)
        try:
            receipt = AdminNotificationReceipt.objects.select_related('notification').get(
                user=request.user,
                notification_id=pk,
                dismissed_at__isnull=True,
            )
        except AdminNotificationReceipt.DoesNotExist:
            return Response({'detail': 'Notification not found.'}, status=status.HTTP_404_NOT_FOUND)

        if not receipt.is_read:
            receipt.is_read = True
            receipt.read_at = timezone.now()
            receipt.save(update_fields=['is_read', 'read_at'])

        return Response(AdminNotificationSerializer(receipt).data)


class AdminNotificationMarkAllReadView(APIView):
    permission_classes = [CanAccessAdminAPI]

    def post(self, request):
        ensure_admin_notification_receipts(request.user)
        now = timezone.now()
        updated = AdminNotificationReceipt.objects.filter(
            user=request.user,
            is_read=False,
            dismissed_at__isnull=True,
        ).update(is_read=True, read_at=now)
        return Response({'message': f'Marked {updated} notifications as read.', 'updated_count': updated})


class AdminNotificationDetailView(APIView):
    permission_classes = [CanAccessAdminAPI]

    def delete(self, request, pk):
        ensure_admin_notification_receipts(request.user)
        try:
            receipt = AdminNotificationReceipt.objects.get(
                user=request.user,
                notification_id=pk,
                dismissed_at__isnull=True,
            )
        except AdminNotificationReceipt.DoesNotExist:
            return Response({'detail': 'Notification not found.'}, status=status.HTTP_404_NOT_FOUND)

        receipt.dismissed_at = timezone.now()
        receipt.save(update_fields=['dismissed_at'])
        return Response(status=status.HTTP_204_NO_CONTENT)

