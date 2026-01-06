"""
Admin Dashboard Views - REST API endpoints for admin panel.
All views require admin authentication.
"""

import asyncio
from datetime import timedelta

from django.utils import timezone
from django.db import connection
from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from asgiref.sync import async_to_sync

from .models import Report, Ban, AuditLog, AnalyticsSnapshot
from .serializers import (
    ReportSerializer, ReportActionSerializer,
    BanSerializer, CreateBanSerializer, RevokeBanSerializer,
    AuditLogSerializer, AnalyticsSnapshotSerializer,
    LiveStatsSerializer, SessionSerializer, RoomSerializer,
    SystemHealthSerializer
)
from .permissions import IsAdminUser, IsSuperUser
from .services.redis_stats import redis_stats
from .services.ban_manager import ban_manager
from .services.audit_logger import audit_logger
from .services.session_control import session_control


def get_client_ip(request):
    """Get client IP from request."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


class StandardPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = 'page_size'
    max_page_size = 100


# ─────────────────────────────────────────────────────────────
# Live Statistics
# ─────────────────────────────────────────────────────────────

class LiveStatsView(APIView):
    """Get real-time statistics from Redis."""
    
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        stats = async_to_sync(redis_stats.get_live_stats)()
        serializer = LiveStatsSerializer(stats)
        return Response(serializer.data)


class ActiveSessionsView(APIView):
    """Get list of active sessions."""
    
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        limit = min(int(request.query_params.get('limit', 100)), 500)
        sessions = async_to_sync(redis_stats.get_active_sessions)(limit=limit)
        serializer = SessionSerializer(sessions, many=True)
        return Response(serializer.data)


class ActiveRoomsView(APIView):
    """Get list of active rooms."""
    
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        limit = min(int(request.query_params.get('limit', 50)), 200)
        rooms = async_to_sync(redis_stats.get_active_rooms)(limit=limit)
        serializer = RoomSerializer(rooms, many=True)
        return Response(serializer.data)


# ─────────────────────────────────────────────────────────────
# Reports
# ─────────────────────────────────────────────────────────────

class ReportViewSet(viewsets.ModelViewSet):
    """ViewSet for managing reports."""
    
    queryset = Report.objects.all()
    serializer_class = ReportSerializer
    permission_classes = [IsAdminUser]
    pagination_class = StandardPagination
    
    def get_queryset(self):
        qs = super().get_queryset()
        
        # Filter by status
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        
        # Filter by reason
        reason_filter = self.request.query_params.get('reason')
        if reason_filter:
            qs = qs.filter(reason=reason_filter)
        
        # Filter by date range
        date_from = self.request.query_params.get('from')
        if date_from:
            qs = qs.filter(created_at__gte=date_from)
        
        date_to = self.request.query_params.get('to')
        if date_to:
            qs = qs.filter(created_at__lte=date_to)
        
        return qs
    
    @action(detail=True, methods=['post'])
    def take_action(self, request, pk=None):
        """Take action on a report."""
        report = self.get_object()
        serializer = ReportActionSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        action_type = serializer.validated_data['action']
        admin_notes = serializer.validated_data.get('admin_notes', '')
        ban_duration = serializer.validated_data.get('ban_duration_hours', 24)
        
        # Update report
        report.status = Report.StatusChoice.ACTIONED
        report.reviewed_at = timezone.now()
        report.reviewed_by = request.user
        report.admin_notes = admin_notes
        
        # Handle action
        if action_type == 'dismiss':
            report.status = Report.StatusChoice.DISMISSED
            report.action_taken = Report.ActionChoice.NONE
        elif action_type == 'warning':
            report.action_taken = Report.ActionChoice.WARNING
        elif action_type == 'temp_ban':
            report.action_taken = Report.ActionChoice.TEMP_BAN
            # Create ban
            async_to_sync(ban_manager.create_ban)(
                ban_type='ip_hash',
                ban_value=report.reported_ip_hash,
                reason=f"Report #{report.id}: {report.reason}",
                admin_user=request.user,
                is_permanent=False,
                duration_hours=ban_duration,
                source_report_id=report.id,
            )
        elif action_type == 'perm_ban':
            report.action_taken = Report.ActionChoice.PERM_BAN
            # Create permanent ban
            async_to_sync(ban_manager.create_ban)(
                ban_type='ip_hash',
                ban_value=report.reported_ip_hash,
                reason=f"Report #{report.id}: {report.reason}",
                admin_user=request.user,
                is_permanent=True,
                source_report_id=report.id,
            )
        
        report.save()
        
        # Audit log
        async_to_sync(audit_logger.log_report_action)(
            admin_user=request.user,
            report_id=report.id,
            action_taken=action_type,
            ip_address=get_client_ip(request),
        )
        
        return Response(ReportSerializer(report).data)
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get report statistics."""
        stats = Report.objects.aggregate(
            total=Count('id'),
            pending=Count('id', filter=Q(status='pending')),
            reviewed=Count('id', filter=Q(status='reviewed')),
            actioned=Count('id', filter=Q(status='actioned')),
            dismissed=Count('id', filter=Q(status='dismissed')),
        )
        
        # Recent counts
        today = timezone.now().date()
        stats['today'] = Report.objects.filter(created_at__date=today).count()
        stats['this_week'] = Report.objects.filter(
            created_at__gte=timezone.now() - timedelta(days=7)
        ).count()
        
        return Response(stats)


# ─────────────────────────────────────────────────────────────
# Bans
# ─────────────────────────────────────────────────────────────

class BanViewSet(viewsets.ModelViewSet):
    """ViewSet for managing bans."""
    
    queryset = Ban.objects.all()
    serializer_class = BanSerializer
    permission_classes = [IsAdminUser]
    pagination_class = StandardPagination
    
    def get_queryset(self):
        qs = super().get_queryset()
        
        # Filter by type
        ban_type = self.request.query_params.get('type')
        if ban_type:
            qs = qs.filter(ban_type=ban_type)
        
        # Filter by active/revoked
        active_only = self.request.query_params.get('active')
        if active_only == 'true':
            qs = qs.filter(is_revoked=False).filter(
                Q(is_permanent=True) | Q(expires_at__gt=timezone.now())
            )
        elif active_only == 'false':
            qs = qs.filter(Q(is_revoked=True) | Q(expires_at__lte=timezone.now()))
        
        return qs
    
    def create(self, request, *args, **kwargs):
        """Create a new ban."""
        serializer = CreateBanSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        result = async_to_sync(ban_manager.create_ban)(
            ban_type=serializer.validated_data['ban_type'],
            ban_value=serializer.validated_data['ban_value'],
            reason=serializer.validated_data['reason'],
            admin_user=request.user,
            is_permanent=serializer.validated_data.get('is_permanent', False),
            duration_hours=serializer.validated_data.get('duration_hours', 24),
            source_report_id=serializer.validated_data.get('source_report_id'),
        )
        
        if result['success']:
            # Audit log
            async_to_sync(audit_logger.log_ban_create)(
                admin_user=request.user,
                ban_id=result['ban_id'],
                ban_type=serializer.validated_data['ban_type'],
                reason=serializer.validated_data['reason'],
                ip_address=get_client_ip(request),
            )
            
            ban = Ban.objects.get(id=result['ban_id'])
            return Response(BanSerializer(ban).data, status=status.HTTP_201_CREATED)
        else:
            return Response({'error': result.get('error')}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def revoke(self, request, pk=None):
        """Revoke a ban."""
        serializer = RevokeBanSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        result = async_to_sync(ban_manager.revoke_ban)(
            ban_id=pk,
            admin_user=request.user,
            revoke_reason=serializer.validated_data.get('reason', ''),
        )
        
        if result['success']:
            # Audit log
            async_to_sync(audit_logger.log_ban_revoke)(
                admin_user=request.user,
                ban_id=pk,
                reason=serializer.validated_data.get('reason', ''),
                ip_address=get_client_ip(request),
            )
            
            ban = Ban.objects.get(id=pk)
            return Response(BanSerializer(ban).data)
        else:
            return Response({'error': result.get('error')}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get ban statistics."""
        stats = Ban.objects.aggregate(
            total=Count('id'),
            active=Count('id', filter=Q(is_revoked=False) & (Q(is_permanent=True) | Q(expires_at__gt=timezone.now()))),
            permanent=Count('id', filter=Q(is_permanent=True, is_revoked=False)),
            revoked=Count('id', filter=Q(is_revoked=True)),
        )
        
        # Count by type
        stats['by_type'] = list(
            Ban.objects.filter(is_revoked=False)
            .values('ban_type')
            .annotate(count=Count('id'))
        )
        
        return Response(stats)


# ─────────────────────────────────────────────────────────────
# Session Control
# ─────────────────────────────────────────────────────────────

class SessionControlView(APIView):
    """Control active sessions."""
    
    permission_classes = [IsAdminUser]
    
    def post(self, request, action_type):
        """Handle session control actions."""
        
        if action_type == 'kick':
            session_id = request.data.get('session_id')
            reason = request.data.get('reason', 'Admin action')
            
            if not session_id:
                return Response({'error': 'session_id required'}, status=status.HTTP_400_BAD_REQUEST)
            
            result = async_to_sync(session_control.kick_session)(session_id, reason)
            
            if result['success']:
                async_to_sync(audit_logger.log_session_kick)(
                    admin_user=request.user,
                    session_hash=session_id,
                    reason=reason,
                    ip_address=get_client_ip(request),
                )
            
            return Response(result)
        
        elif action_type == 'kill_room':
            room_id = request.data.get('room_id')
            reason = request.data.get('reason', 'Admin action')
            
            if not room_id:
                return Response({'error': 'room_id required'}, status=status.HTTP_400_BAD_REQUEST)
            
            result = async_to_sync(session_control.kill_room)(room_id, reason)
            
            if result['success']:
                async_to_sync(audit_logger.log_room_kill)(
                    admin_user=request.user,
                    room_id=room_id,
                    reason=reason,
                    ip_address=get_client_ip(request),
                )
            
            return Response(result)
        
        elif action_type == 'evict_queue':
            session_id = request.data.get('session_id')
            mode = request.data.get('mode', 'video')
            
            if not session_id:
                return Response({'error': 'session_id required'}, status=status.HTTP_400_BAD_REQUEST)
            
            result = async_to_sync(session_control.evict_from_queue)(session_id, mode)
            return Response(result)
        
        return Response({'error': 'Unknown action'}, status=status.HTTP_400_BAD_REQUEST)


# ─────────────────────────────────────────────────────────────
# Audit Logs
# ─────────────────────────────────────────────────────────────

class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for viewing audit logs (read-only)."""
    
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminUser]
    pagination_class = StandardPagination
    
    def get_queryset(self):
        qs = super().get_queryset()
        
        # Filter by action type
        action_type = self.request.query_params.get('action_type')
        if action_type:
            qs = qs.filter(action_type=action_type)
        
        # Filter by admin
        admin_id = self.request.query_params.get('admin_id')
        if admin_id:
            qs = qs.filter(admin_user_id=admin_id)
        
        # Filter by date
        date_from = self.request.query_params.get('from')
        if date_from:
            qs = qs.filter(timestamp__gte=date_from)
        
        date_to = self.request.query_params.get('to')
        if date_to:
            qs = qs.filter(timestamp__lte=date_to)
        
        return qs


# ─────────────────────────────────────────────────────────────
# Analytics
# ─────────────────────────────────────────────────────────────

class AnalyticsView(APIView):
    """Analytics data for charts and trends."""
    
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        days = min(int(request.query_params.get('days', 30)), 90)
        
        snapshots = AnalyticsSnapshot.objects.filter(
            snapshot_date__gte=timezone.now().date() - timedelta(days=days)
        ).order_by('snapshot_date')
        
        serializer = AnalyticsSnapshotSerializer(snapshots, many=True)
        
        return Response({
            'snapshots': serializer.data,
            'summary': self._calculate_summary(snapshots)
        })
    
    def _calculate_summary(self, snapshots):
        if not snapshots:
            return {}
        
        total_sessions = sum(s.total_sessions for s in snapshots)
        total_matches = sum(s.total_matches for s in snapshots)
        
        return {
            'total_sessions': total_sessions,
            'total_matches': total_matches,
            'avg_daily_sessions': total_sessions // len(snapshots) if snapshots else 0,
            'peak_concurrent': max((s.peak_concurrent for s in snapshots), default=0),
        }


# ─────────────────────────────────────────────────────────────
# System Health
# ─────────────────────────────────────────────────────────────

class SystemHealthView(APIView):
    """System health check."""
    
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # Redis health
        redis_health = async_to_sync(redis_stats.get_redis_health)()
        
        # Database health
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            db_health = {'status': 'healthy'}
        except Exception as e:
            db_health = {'status': 'unhealthy', 'error': str(e)}
        
        # Channels health
        try:
            from channels.layers import get_channel_layer
            channel_layer = get_channel_layer()
            channels_health = {'status': 'healthy', 'backend': str(type(channel_layer).__name__)}
        except Exception as e:
            channels_health = {'status': 'unhealthy', 'error': str(e)}
        
        return Response({
            'redis': redis_health,
            'database': db_health,
            'channels': channels_health,
            'timestamp': timezone.now().isoformat()
        })
