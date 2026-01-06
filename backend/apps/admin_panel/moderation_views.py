"""
Additional admin views for moderation visibility features.
Extends apps/admin_panel/views.py with session context and observation endpoints.
"""

import logging
from datetime import datetime
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from channels.db import database_sync_to_async

from apps.core.utils import SessionManager
from apps.core.geo_service import GeoLocationService
from .models import AdminObservation, AdminAuditLog, Report
from .serializers import ReportSerializer

logger = logging.getLogger(__name__)


class SessionContextView(APIView):
    """
    Get comprehensive session context for moderation.
    Includes session info, geolocation, messages, reports.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    async def get(self, request, session_id):
        """Get full session context."""
        try:
            session_manager = SessionManager()
            geo_service = GeoLocationService()
            
            # Get session context
            context = await session_manager.get_session_context(session_id)
            
            if not context['session_info']:
                return Response(
                    {'error': f'Session {session_id} not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Add geolocation data
            ip_address = context['session_info'].get('ip_address')
            if ip_address:
                geo_context = geo_service.get_full_context(ip_address)
                context['geolocation'] = geo_context
            
            # Get related reports (async DB query)
            reports = await self._get_reports_for_session(session_id)
            context['related_reports'] = reports
            
            # Log admin action
            await self._log_action(
                request.user,
                'view_session_context',
                'session',
                session_id,
                request
            )
            
            return Response(context)
            
        except Exception as e:
            logger.error(f"Failed to get session context: {e}")
            return Response(
                {'error': 'Failed to retrieve session context'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @database_sync_to_async
    def _get_reports_for_session(self, session_id):
        """Get reports related to this session."""
        reports = Report.objects.filter(
            reported_session=session_id
        ).order_by('-created_at')[:10]
        
        return [
            {
                'id': str(r.id),
                'reason': r.reason,
                'status': r.status,
                'created_at': r.created_at.isoformat()
            }
            for r in reports
        ]
    
    @database_sync_to_async
    def _log_action(self, admin, action, target_type, target_id, request):
        """Log admin action."""
        AdminAuditLog.objects.create(
            admin=admin,
            action=action,
            target_type=target_type,
            target_id=target_id,
            ip_address=self._get_client_ip(request)
        )
    
    def _get_client_ip(self, request):
        """Extract client IP."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')


class SessionMessagesView(APIView):
    """Get recent chat messages for a session/room."""
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    async def get(self, request, session_id):
        """Get recent messages."""
        try:
            session_manager = SessionManager()
            
            # Get session info to find room_id
            session_info = await session_manager.get_session_info(session_id)
            
            if not session_info:
                return Response(
                    {'error': f'Session {session_id} not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            room_id = session_info.get('room_id')
            if not room_id:
                return Response(
                    {'messages': [], 'info': 'Session not in a room'},
                    status=status.HTTP_200_OK
                )
            
            # Get messages
            limit = int(request.query_params.get('limit', 50))
            messages = await session_manager.get_recent_messages(room_id, limit=limit)
            
            # Log admin action
            await self._log_action(
                request.user,
                'view_chat_messages',
                'session',
                session_id,
                request
            )
            
            return Response({
                'session_id': session_id,
                'room_id': room_id,
                'messages': messages,
                'count': len(messages)
            })
            
        except Exception as e:
            logger.error(f"Failed to get session messages: {e}")
            return Response(
                {'error': 'Failed to retrieve messages'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @database_sync_to_async
    def _log_action(self, admin, action, target_type, target_id, request):
        """Log admin action."""
        AdminAuditLog.objects.create(
            admin=admin,
            action=action,
            target_type=target_type,
            target_id=target_id,
            ip_address=self._get_client_ip(request)
        )
    
    def _get_client_ip(self, request):
        """Extract client IP."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')


class ObserveSessionView(APIView):
    """Start or stop observing a session."""
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    async def post(self, request):
        """Start observing a session."""
        session_id = request.data.get('session_id')
        room_id = request.data.get('room_id')
        reason = request.data.get('reason', 'Admin moderation')
        
        if not session_id or not room_id:
            return Response(
                {'error': 'session_id and room_id are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            session_manager = SessionManager()
            
            # Mark as being observed
            await session_manager.add_observer(session_id, request.user.id)
            
            # Create observation record
            observation = await self._create_observation(
                request.user,
                session_id,
                room_id,
                reason
            )
            
            # Log action
            await self._log_action(
                request.user,
                'watch_session',
                'session',
                session_id,
                request,
                {'room_id': room_id, 'observation_id': str(observation.id)}
            )
            
            # Return WebSocket URL for observation
            ws_url = f"/ws/admin/observe/{room_id}/"
            
            return Response({
                'message': 'Observation started',
                'observation_id': str(observation.id),
                'websocket_url': ws_url,
                'room_id': room_id
            })
            
        except Exception as e:
            logger.error(f"Failed to start observation: {e}")
            return Response(
                {'error': 'Failed to start observation'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    async def delete(self, request):
        """Stop observing a session."""
        session_id = request.data.get('session_id')
        observation_id = request.data.get('observation_id')
        
        if not session_id:
            return Response(
                {'error': 'session_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            session_manager = SessionManager()
            
            # Remove observer
            await session_manager.remove_observer(session_id, request.user.id)
            
            # End observation record
            if observation_id:
                await self._end_observation(observation_id)
            
            return Response({'message': 'Observation ended'})
            
        except Exception as e:
            logger.error(f"Failed to end observation: {e}")
            return Response(
                {'error': 'Failed to end observation'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @database_sync_to_async
    def _create_observation(self, admin, session_id, room_id, reason):
        """Create AdminObservation record."""
        observation = AdminObservation.objects.create(
            admin=admin,
            session_id=session_id,
            room_id=room_id,
            reason=reason
        )
        return observation
    
    @database_sync_to_async
    def _end_observation(self, observation_id):
        """End AdminObservation record."""
        try:
            import uuid
            observation = AdminObservation.objects.get(id=uuid.UUID(observation_id))
            observation.ended_at = timezone.now()
            observation.save()
        except AdminObservation.DoesNotExist:
            logger.warning(f"Observation {observation_id} not found")
    
    @database_sync_to_async
    def _log_action(self, admin, action, target_type, target_id, request, details=None):
        """Log admin action."""
        AdminAuditLog.objects.create(
            admin=admin,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details or {},
            ip_address=self._get_client_ip(request)
        )
    
    def _get_client_ip(self, request):
        """Extract client IP."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '0.0.0.0')
