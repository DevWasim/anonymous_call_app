"""
Admin panel REST API views.
All views require admin authentication.
"""

import logging
from datetime import datetime, timedelta
from django.contrib.auth import authenticate, login, logout
from django.utils import timezone
from django.db.models import Count
from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from channels.db import database_sync_to_async

from apps.core.utils import StatsManager, BanManager, RedisManager
from .models import Report, Ban, SessionLog, AdminAuditLog, DailyStats
from .serializers import (
    ReportSerializer, ReportCreateSerializer,
    BanSerializer, BanCreateSerializer,
    SessionLogSerializer, AdminAuditLogSerializer,
    DailyStatsSerializer, LiveStatsSerializer,
    AdminLoginSerializer, ForceDisconnectSerializer
)

logger = logging.getLogger(__name__)


class AdminLoginView(APIView):
    """
    Admin login endpoint.
    Only staff users can log in.
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = AdminLoginSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
        
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']
        
        user = authenticate(request, username=username, password=password)
        
        if user is None:
            return Response(
                {'error': 'Invalid credentials'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        if not user.is_staff:
            return Response(
                {'error': 'Access denied. Admin privileges required.'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        login(request, user)
        
        # Log admin login
        self._log_admin_action(user, 'login', request)
        
        return Response({
            'message': 'Login successful',
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'is_superuser': user.is_superuser
            },
            'session_key': request.session.session_key
        })
    
    def _log_admin_action(self, user, action, request):
        """Log admin action to audit log."""
        AdminAuditLog.objects.create(
            admin=user,
            action=action,
            ip_address=self._get_client_ip(request)
        )
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')


class AdminLogoutView(APIView):
    """Admin logout endpoint."""
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def post(self, request):
        # Log logout
        AdminAuditLog.objects.create(
            admin=request.user,
            action='logout',
            ip_address=self._get_client_ip(request)
        )
        
        logout(request)
        return Response({'message': 'Logout successful'})
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')


class AdminMeView(APIView):
    """Get current admin user info."""
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        user = request.user
        return Response({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'is_superuser': user.is_superuser,
            'date_joined': user.date_joined.isoformat()
        })




class LiveStatsView(APIView):
    """
    Get real-time statistics from Redis.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        import asyncio
        
        stats_manager = StatsManager()
        
        # Run async operation in event loop
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        stats = loop.run_until_complete(stats_manager.get_all_stats())
        
        serializer = LiveStatsSerializer(stats)
        return Response(serializer.data)


class ActiveSessionsView(APIView):
    """
    Get all active sessions from Redis.
    Provides real-time list of connected users.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        import asyncio
        from apps.core.utils import SessionManager
        
        try:
            # Get or create event loop
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            # Run async operations
            session_manager = SessionManager()
            sessions = loop.run_until_complete(session_manager.get_active_sessions())
            
            # Log admin action (sync)
            AdminAuditLog.objects.create(
                admin=request.user,
                action='view_stats',
                target_type='sessions',
                target_id='active',
                ip_address=self._get_client_ip(request)
            )
            
            return Response({
                'count': len(sessions),
                'sessions': sessions,
                'timestamp': datetime.utcnow().isoformat()
            })
        except Exception as e:
            logger.error(f"Failed to get active sessions: {e}")
            return Response(
                {'error': 'Failed to retrieve active sessions'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')


class ActiveRoomsView(APIView):
    """
    Get all active rooms from Redis.
    Provides real-time list of active conversations.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        import asyncio
        from apps.core.utils import SessionManager
        
        try:
            # Get or create event loop
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            # Run async operations
            session_manager = SessionManager()
            rooms = loop.run_until_complete(session_manager.get_active_rooms())
            
            # Log admin action (sync)
            AdminAuditLog.objects.create(
                admin=request.user,
                action='view_stats',
                target_type='rooms',
                target_id='active',
                ip_address=self._get_client_ip(request)
            )
            
            return Response({
                'count': len(rooms),
                'rooms': rooms,
                'timestamp': datetime.utcnow().isoformat()
            })
        except Exception as e:
            logger.error(f"Failed to get active rooms: {e}")
            return Response(
                {'error': 'Failed to retrieve active rooms'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')



class ReportViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing reports.
    """
    queryset = Report.objects.all()
    serializer_class = ReportSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filterset_fields = ['status', 'reason', 'mode']
    search_fields = ['reported_session', 'reporter_session', 'description']
    ordering_fields = ['created_at', 'status']
    
    def get_serializer_class(self):
        if self.action == 'create':
            return ReportCreateSerializer
        return ReportSerializer
    
    @action(detail=True, methods=['post'])
    def review(self, request, pk=None):
        """Mark report as reviewed."""
        report = self.get_object()
        report.status = 'reviewed'
        report.reviewed_by = request.user
        report.review_notes = request.data.get('notes', '')
        report.save()
        
        # Log action
        self._log_action(request, 'review_report', 'report', str(report.id))
        
        return Response(ReportSerializer(report).data)

    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        """Mark report as resolved with timestamp."""
        report = self.get_object()
        report.status = 'actioned'
        report.resolved_at = timezone.now()
        report.reviewed_by = request.user
        report.review_notes = request.data.get('notes', '')
        report.save()
        
        # Update Redis pending reports counter and notify stats
        from apps.core.utils import StatsManager
        import asyncio
        stats_manager = StatsManager()
        try:
            loop = asyncio.get_event_loop()
            async def update_and_notify():
                redis = await StatsManager().redis_manager.get_connection()
                await redis.decr('reports:pending')
                await stats_manager.notify_admin_stats()
            
            if loop.is_running():
                asyncio.create_task(update_and_notify())
            else:
                loop.run_until_complete(update_and_notify())
        except Exception:
            pass
        
        # Log action
        self._log_action(request, 'review_report', 'report', str(report.id), {'status': 'resolved'})
        
        return Response(ReportSerializer(report).data)
    
    @action(detail=True, methods=['post'])
    def ban(self, request, pk=None):
        """Ban the reported user directly from the report."""
        report = self.get_object()
        
        # Create Ban
        from .models import Ban
        ban = Ban.objects.create(
            identifier=report.reported_session,
            identifier_type='session',
            reason=f"Banned from Report #{report.id}: {report.reason}",
            related_report=report,
            created_by=request.user,
            expires_at=timezone.now() + timedelta(days=7) # Default 7 days
        )
        
        # Sync to Redis
        ban_manager = BanManager()
        import asyncio
        asyncio.get_event_loop().run_until_complete(
            ban_manager.add_ban(ban.identifier, ban.reason, 168) # 7 days
        )
        
        # Resolve Report
        report.status = 'actioned'
        report.resolved_at = timezone.now()
        report.reviewed_by = request.user
        report.review_notes = f"Auto-resolved after ban {ban.id}"
        report.save()
        
        # Log actions
        self._log_action(request, 'ban_user', 'report', str(report.id), {'ban_id': str(ban.id)})
        
        return Response({
            'report': ReportSerializer(report).data,
            'ban': BanSerializer(ban).data
        })
    
    @action(detail=True, methods=['post'])
    def dismiss(self, request, pk=None):
        """Dismiss report."""
        report = self.get_object()
        report.status = 'dismissed'
        report.resolved_at = timezone.now()
        report.reviewed_by = request.user
        report.review_notes = request.data.get('notes', '')
        report.save()
        
        # Update stats
        from apps.core.utils import StatsManager
        import asyncio
        stats_manager = StatsManager()
        try:
            loop = asyncio.get_event_loop()
            async def update_and_notify():
                redis = await RedisManager().get_connection()
                await redis.decr('reports:pending')
                await stats_manager.notify_admin_stats()
            
            if loop.is_running():
                asyncio.create_task(update_and_notify())
            else:
                loop.run_until_complete(update_and_notify())
        except Exception:
            pass

        # Log action
        self._log_action(request, 'dismiss_report', 'report', str(report.id))
        
        return Response(ReportSerializer(report).data)
    
    @action(detail=True, methods=['post'])
    def action_taken(self, request, pk=None):
        """Mark that action was taken on report."""
        report = self.get_object()
        report.status = 'actioned'
        report.resolved_at = timezone.now()
        report.reviewed_by = request.user
        report.review_notes = request.data.get('notes', '')
        report.save()
        
        return Response(ReportSerializer(report).data)
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get report statistics."""
        total = Report.objects.count()
        pending = Report.objects.filter(status='pending').count()
        today = Report.objects.filter(
            created_at__date=timezone.now().date()
        ).count()
        
        by_status = Report.objects.values('status').annotate(
            count=Count('id')
        )
        by_reason = Report.objects.values('reason').annotate(
            count=Count('id')
        )
        
        return Response({
            'total': total,
            'pending': pending,
            'today': today,
            'by_status': list(by_status),
            'by_reason': list(by_reason)
        })
    
    def _log_action(self, request, action, target_type, target_id, details=None):
        AdminAuditLog.objects.create(
            admin=request.user,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details or {},
            ip_address=self._get_client_ip(request)
        )
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')


class BanViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing bans.
    """
    queryset = Ban.objects.all()
    serializer_class = BanSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filterset_fields = ['identifier_type', 'is_active']
    search_fields = ['identifier', 'reason']
    ordering_fields = ['created_at', 'expires_at']
    
    def get_serializer_class(self):
        if self.action == 'create':
            return BanCreateSerializer
        return BanSerializer
    
    def perform_create(self, serializer):
        ban = serializer.save(created_by=self.request.user)
        
        # Add to Redis for fast lookup
        import asyncio
        ban_manager = BanManager()
        
        duration_hours = None
        if ban.expires_at:
            delta = ban.expires_at - timezone.now()
            duration_hours = int(delta.total_seconds() / 3600)
        
        asyncio.get_event_loop().run_until_complete(
            ban_manager.add_ban(
                ban.identifier,
                ban.reason,
                duration_hours
            )
        )
        
        # Log action
        self._log_action(self.request, 'ban_user', 'ban', str(ban.id), {
            'identifier': ban.identifier,
            'type': ban.identifier_type
        })
    
    @action(detail=True, methods=['post'])
    def lift(self, request, pk=None):
        """Lift/deactivate a ban."""
        ban = self.get_object()
        ban.is_active = False
        ban.lifted_at = timezone.now()
        ban.lifted_by = request.user
        ban.save()
        
        # Remove from Redis
        import asyncio
        ban_manager = BanManager()
        asyncio.get_event_loop().run_until_complete(
            ban_manager.remove_ban(ban.identifier)
        )
        
        # Log action
        self._log_action(request, 'unban_user', 'ban', str(ban.id), {
            'identifier': ban.identifier
        })
        
        return Response(BanSerializer(ban).data)
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get ban statistics."""
        total = Ban.objects.count()
        active = Ban.objects.filter(is_active=True).count()
        today = Ban.objects.filter(
            created_at__date=timezone.now().date()
        ).count()
        
        by_type = Ban.objects.values('identifier_type').annotate(
            count=Count('id')
        )
        
        return Response({
            'total': total,
            'active': active,
            'today': today,
            'by_type': list(by_type)
        })
    
    def _log_action(self, request, action, target_type, target_id, details=None):
        AdminAuditLog.objects.create(
            admin=request.user,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details or {},
            ip_address=self._get_client_ip(request)
        )
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')


class SessionLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing session logs (read-only).
    """
    queryset = SessionLog.objects.all()
    serializer_class = SessionLogSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filterset_fields = ['mode', 'was_matched']
    ordering_fields = ['started_at', 'duration_seconds']
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get session statistics."""
        today = timezone.now().date()
        week_ago = today - timedelta(days=7)
        
        total = SessionLog.objects.count()
        today_count = SessionLog.objects.filter(started_at__date=today).count()
        week_count = SessionLog.objects.filter(started_at__date__gte=week_ago).count()
        
        by_mode = SessionLog.objects.values('mode').annotate(count=Count('id'))
        
        return Response({
            'total': total,
            'today': today_count,
            'this_week': week_count,
            'by_mode': list(by_mode)
        })


class AdminAuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing admin audit logs (read-only).
    """
    queryset = AdminAuditLog.objects.all()
    serializer_class = AdminAuditLogSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filterset_fields = ['action', 'admin']
    ordering_fields = ['timestamp']


class DailyStatsViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing daily statistics (read-only).
    """
    queryset = DailyStats.objects.all()
    serializer_class = DailyStatsSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    ordering_fields = ['date']
    
    @action(detail=False, methods=['get'])
    def range(self, request):
        """Get stats for a date range."""
        start_date = request.query_params.get('start')
        end_date = request.query_params.get('end')
        
        queryset = self.get_queryset()
        
        if start_date:
            queryset = queryset.filter(date__gte=start_date)
        if end_date:
            queryset = queryset.filter(date__lte=end_date)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class KillRoomView(APIView):
    """
    Force-terminate an active room.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    async def post(self, request):
        room_id = request.data.get('room_id')
        if not room_id:
            return Response({'error': 'room_id is required'}, status=status.HTTP_400_BAD_REQUEST)
            
        # Notify room via channel layer to terminate
        from channels.layers import get_channel_layer
        channel_layer = get_channel_layer()
        
        await channel_layer.group_send(
            f"room_{room_id}",
            {
                "type": "room_terminated",
                "reason": "Admin closed the room"
            }
        )
        
        # Cleanup room metadata in Redis
        from apps.core.utils import RedisManager
        redis = await RedisManager().get_connection()
        await redis.delete(f"room:{room_id}")
        
        # Decrement active rooms counter
        from apps.core.utils import StatsManager
        await StatsManager().decrement_active_rooms()
        
        # Log action
        await database_sync_to_async(AdminAuditLog.objects.create)(
            admin=request.user,
            action='kill_room',
            target_type='room',
            target_id=room_id,
            ip_address=self._get_client_ip(request)
        )
        
        return Response({'message': f'Room {room_id} terminated'})
        
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')

class RemoveFromQueueView(APIView):
    """
    Remove a user from the matchmaking queue.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    async def post(self, request):
        session_id = request.data.get('session_id')
        mode = request.data.get('mode') # video, audio, text
        
        if not session_id or not mode:
            return Response({'error': 'session_id and mode are required'}, status=status.HTTP_400_BAD_REQUEST)
            
        from apps.core.utils import RedisManager
        redis = await RedisManager().get_connection()
        
        # Remove from specific queue
        queue_key = f"queue:{mode}"
        await redis.lrem(queue_key, 0, session_id)
        
        # Log action
        await database_sync_to_async(AdminAuditLog.objects.create)(
            admin=request.user,
            action='remove_from_queue',
            target_type='session',
            target_id=session_id,
            details={'mode': mode},
            ip_address=self._get_client_ip(request)
        )
        
        return Response({'message': f'User {session_id} removed from {mode} queue'})

    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')

class ForceDisconnectView(APIView):
    """
    Force disconnect a user session.
    Uses SessionManager for comprehensive cleanup.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    async def post(self, request):
        serializer = ForceDisconnectSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session_id = serializer.validated_data['session_id']
        reason = serializer.validated_data.get('reason', 'Admin action')
        
        try:
            # Use SessionManager for comprehensive cleanup
            from apps.core.utils import SessionManager
            session_manager = SessionManager()
            
            # Check if session exists
            session_info = await session_manager.get_session_info(session_id)
            
            if not session_info:
                return Response(
                    {'error': f'Session {session_id} not found or already disconnected'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Cleanup session
            cleanup_report = await session_manager.cleanup_session(session_id)
            
            # Notify user via channel layer (if still connected)
            from channels.layers import get_channel_layer
            channel_layer = get_channel_layer()
            
            if channel_layer:
                await channel_layer.group_send(
                    f"user_{session_id}",
                    {
                        "type": "force_disconnect",
                        "message": reason
                    }
                )
            
            # Update stats
            from apps.core.utils import StatsManager
            await StatsManager().notify_admin_stats()
            
            # Log action
            await database_sync_to_async(AdminAuditLog.objects.create)(
                admin=request.user,
                action='force_disconnect',
                target_type='session',
                target_id=session_id,
                details={
                    'reason': reason,
                    'cleanup_report': cleanup_report
                },
                ip_address=self._get_client_ip(request)
            )
            
            return Response({
                'message': f'Session {session_id} disconnected successfully',
                'session_id': session_id,
                'cleanup_report': cleanup_report
            })
        
        except Exception as e:
            logger.error(f"Failed to force disconnect session {session_id}: {e}")
            return Response(
                {'error': 'Failed to disconnect session', 'details': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')



# Public endpoint for submitting reports
class PublicReportView(APIView):
    """
    Public endpoint for users to submit reports.
    No authentication required.
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        # Get session info from request
        session_id = request.data.get('reporter_session')
        
        if not session_id:
            return Response(
                {'error': 'Session ID required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = ReportCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
        
        report = serializer.save(
            reporter_session=session_id,
            ip_address=self._get_client_ip(request)
        )
        
        # Increment Redis pending reports counter and notify admins
        from apps.core.utils import RedisManager, StatsManager
        import asyncio
        try:
            async def incr_and_notify():
                redis = await RedisManager().get_connection()
                await redis.incr('reports:pending')
                await StatsManager().notify_admin_stats()
            
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.create_task(incr_and_notify())
            else:
                loop.run_until_complete(incr_and_notify())
        except Exception:
            pass
        
        return Response({
            'message': 'Report submitted successfully',
            'report_id': str(report.id)
        }, status=status.HTTP_201_CREATED)
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')
