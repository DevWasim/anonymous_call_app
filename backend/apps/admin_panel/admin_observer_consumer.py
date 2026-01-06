"""
Admin Observer WebSocket consumer.
Allows admins to silently watch active sessions for moderation.
Users are NOT aware of admin presence.
"""

import json
import logging
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from apps.core.utils import SessionManager

logger = logging.getLogger(__name__)


class AdminObserverConsumer(AsyncWebsocketConsumer):
    """
    Silent observer consumer for admin moderation.
    Receives all chatmessages and events without being visible to users.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.room_id = None
        self.admin_user = None
        self.observation_id = None
        self.session_manager = SessionManager()
    
    async def connect(self):
        """Handle WebSocket connection."""
        # Verify admin authentication
        user = self.scope.get('user')
        is_admin = self.scope.get('is_admin', False)
        
        if not is_admin or not user or not user.is_authenticated:
            logger.warning("Observer connection rejected: Not an admin")
            await self.close(code=4003)
            return
        
        self.admin_user = user
        self.room_id = self.scope['url_route']['kwargs'].get('room_id')
        
        if not self.room_id:
            logger.warning("Observer connection rejected: Missing room_id")
            await self.close(code=4001)
            return
        
        try:
            # Accept connection
            await self.accept()
            
            # Join observer group (invisible to room participants)
            await self.channel_layer.group_add(
                f"observer_{self.room_id}",
                self.channel_name
            )
            
            # Create AdminObservation record
            self.observation_id = await self._create_observation()
            
            # Send initial data
            await self._send_initial_context()
            
            logger.info(f"Admin {user.username} observing room {self.room_id}")
            
        except Exception as e:
            logger.error(f"Failed to establish observer connection: {e}")
            await self.close(code=1011)
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection."""
        try:
            # Leave observer group
            if self.room_id:
                await self.channel_layer.group_discard(
                    f"observer_{self.room_id}",
                    self.channel_name
                )
            
            # Close observation record
            if self.observation_id:
                await self._end_observation()
            
            logger.info(f"Admin observer disconnected: {close_code}")
            
        except Exception as e:
            logger.error(f"Error during observer disconnect: {e}")
    
    async def receive(self, text_data):
        """Handle incoming messages from admin."""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'ping':
                await self.send_json({'type': 'pong'})
            elif message_type == 'request_context':
                await self._send_initial_context()
            else:
                logger.warning(f"Unknown observer message type: {message_type}")
                
        except json.JSONDecodeError as e:
            logger.warning(f"Invalid JSON from observer: {e}")
        except Exception as e:
            logger.error(f"Observer receive error: {e}")
    
    async def _send_initial_context(self):
        """Send initial room context and recent messages to admin."""
        try:
            # Get recent messages
            messages = await self.session_manager.get_recent_messages(self.room_id, limit=50)
            
            # Get room info  
            from apps.core.utils import RedisManager
            redis = await RedisManager().get_connection()
            room_data = await redis.get(f"room:{self.room_id}")
            room_info = json.loads(room_data) if room_data else None
            
            await self.send_json({
                'type': 'initial_context',
                'room_id': self.room_id,
                'room_info': room_info,
                'recent_messages': messages,
                'timestamp': datetime.utcnow().isoformat()
            })
            
        except Exception as e:
            logger.error(f"Failed to send initial context: {e}")
    
    # Channel layer event handlers
    
    async def observed_message(self, event):
        """
        Handle message from observed room.
        Relay to admin without echoing to room.
        """
        await self.send_json({
            'type': 'chat_message',
            'content': event['content'],
            'sender_id': event['sender_id'],
            'timestamp': event['timestamp']
        })
    
    async def observed_event(self, event):
        """Handle general observed events (typing, media state, etc.)."""
        await self.send_json({
            'type': 'room_event',
            'event_type': event.get('event_type'),
            'data': event.get('data', {})
        })
    
    # Database operations
    
    @database_sync_to_async
    def _create_observation(self):
        """Create AdminObservation record."""
        from apps.admin_panel.models import AdminObservation, AdminAuditLog
        from apps.core.utils import generate_session_id
        
        # Get session_id from room if available
        session_id = self.scope['url_route']['kwargs'].get('session_id', 'unknown')
        
        observation = AdminObservation.objects.create(
            admin=self.admin_user,
            session_id=session_id,
            room_id=self.room_id,
            reason=f"Observing room {self.room_id}"
        )
        
        # Log in audit log
        AdminAuditLog.objects.create(
            admin=self.admin_user,
            action='watch_session',
            target_type='room',
            target_id=self.room_id,
            details={'observation_id': str(observation.id)},
            ip_address=self._get_client_ip()
        )
        
        return str(observation.id)
    
    @database_sync_to_async
    def _end_observation(self):
        """End AdminObservation record."""
        from apps.admin_panel.models import AdminObservation
        from django.utils import timezone
        
        try:
            import uuid
            observation = AdminObservation.objects.get(id=uuid.UUID(self.observation_id))
            observation.ended_at = timezone.now()
            observation.save()
            logger.info(f"Ended observation {self.observation_id}, duration: {observation.duration_seconds}s")
        except AdminObservation.DoesNotExist:
            logger.warning(f"Observation {self.observation_id} not found")
        except Exception as e:
            logger.error(f"Failed to end observation: {e}")
    
    # Helpers
    
    def _get_client_ip(self):
        """Extract client IP from request."""
        headers = dict(self.scope.get('headers', []))
        x_forwarded_for = headers.get(b'x-forwarded-for')
        if x_forwarded_for:
            return x_forwarded_for.decode().split(',')[0].strip()
        return self.scope.get('client', ['unknown'])[0]
    
    async def send_json(self, data):
        """Helper to send JSON data."""
        await self.send(text_data=json.dumps(data))
