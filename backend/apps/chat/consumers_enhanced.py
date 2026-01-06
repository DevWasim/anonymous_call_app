"""
Enhanced Text Chat WebSocket consumer.
Handles real-time text messaging between matched users.
NOW INCLUDES: Temporary message storage for admin review and observer notifications.
"""

import json
import logging
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from apps.core.utils import sanitize_message, RateLimiter, SessionManager
from apps.matchmaking.services import MatchmakingService

logger = logging.getLogger(__name__)


class ChatConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for text chat.
    Relays messages between matched peers.
    Stores messages temporarily (15 min) for admin moderation.
    """
    
    MAX_MESSAGE_LENGTH = 1000
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session_id = None
        self.room_id = None
        self.service = MatchmakingService()
        self.rate_limiter = RateLimiter()
    
    async def connect(self):
        """Handle WebSocket connection."""
        # Get room_id from URL
        self.room_id = self.scope['url_route']['kwargs'].get('room_id')
        self.session_id = self.scope.get('session_id')
        
        if not self.room_id or not self.session_id:
            logger.warning("Chat connection rejected: Missing room_id or session_id")
            await self.close(code=4001)
            return
        
        # Verify user is part of this room
        room_info = await self.service.get_room_info(self.room_id)
        
        if not room_info:
            logger.warning(f"Chat room {self.room_id} not found")
            await self.close(code=4004)
            return
        
        if self.session_id not in room_info.get('users', []):
            logger.warning(f"Session {self.session_id} not authorized for chat room {self.room_id}")
            await self.close(code=4003)
            return
        
        # Accept connection and join room group
        await self.accept()
        await self.channel_layer.group_add(
            f"chat_{self.room_id}",
            self.channel_name
        )
        
        # Notify partner that user joined chat
        await self.channel_layer.group_send(
            f"chat_{self.room_id}",
            {
                'type': 'user_joined',
                'session_id': self.session_id
            }
        )
        
        logger.info(f"Chat connection accepted: {self.session_id} in room {self.room_id}")
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection."""
        if self.room_id:
            # Notify partner
            await self.channel_layer.group_send(
                f"chat_{self.room_id}",
                {
                    'type': 'user_left',
                    'session_id': self.session_id
                }
            )
            
            # Leave group
            await self.channel_layer.group_discard(
                f"chat_{self.room_id}",
                self.channel_name
            )
            
            logger.info(f"Chat disconnected: {self.session_id}")
    
    async def receive(self, text_data):
        """Handle incoming WebSocket messages."""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            # Rate limit check
            if not await self.rate_limiter.check_message_rate(self.session_id):
                await self.send_json({
                    'type': 'error',
                    'message': 'You are sending messages too fast. Please slow down.'
                })
                return
            
            # Route message to handler
            handlers = {
                'message': self.handle_message,
                'typing': self.handle_typing,
                'stop_typing': self.handle_stop_typing,
            }
            
            handler = handlers.get(message_type)
            if handler:
                await handler(data)
            else:
                await self.send_json({
                    'type': 'error',
                    'message': f'Unknown message type: {message_type}'
                })
                
        except json.JSONDecodeError:
            await self.send_json({
                'type': 'error',
                'message': 'Invalid JSON'
            })
        except Exception as e:
            logger.error(f"Chat error: {e}")
            await self.send_json({
                'type': 'error',
                'message': 'Server error'
            })
    
    async def handle_message(self, data):
        """Handle chat message."""
        content = data.get('content', '')
        
        if not content or not content.strip():
            return
        
        # Sanitize message
        content = sanitize_message(content, self.MAX_MESSAGE_LENGTH)
        
        if not content:
            return
        
        timestamp = datetime.utcnow().isoformat()
        
        # NEW: Store message for admin review (15 min TTL)
        session_manager = SessionManager()
        await session_manager.store_chat_message(
            self.room_id,
            self.session_id,
            content,
            timestamp
        )
        
        # Relay message to room (NO PERMANENT STORAGE)
        await self.channel_layer.group_send(
            f"chat_{self.room_id}",
            {
                'type': 'chat_message',
                'content': content,
                'sender_id': self.session_id,
                'timestamp': timestamp
            }
        )
        
        # NEW: Notify admin observers if any (invisible to users)
        await self.channel_layer.group_send(
            f"observer_{self.room_id}",
            {
                'type': 'observed_message',
                'content': content,
                'sender_id': self.session_id,
                'timestamp': timestamp
            }
        )
    
    async def handle_typing(self, data):
        """Handle typing indicator start."""
        await self.channel_layer.group_send(
            f"chat_{self.room_id}",
            {
                'type': 'typing_indicator',
                'sender_id': self.session_id,
                'is_typing': True
            }
        )
    
    async def handle_stop_typing(self, data):
        """Handle typing indicator stop."""
        await self.channel_layer.group_send(
            f"chat_{self.room_id}",
            {
                'type': 'typing_indicator',
                'sender_id': self.session_id,
                'is_typing': False
            }
        )
    
    # Channel layer event handlers
    
    async def user_joined(self, event):
        """Handle user joined event."""
        if event['session_id'] != self.session_id:
            await self.send_json({
                'type': 'system',
                'message': 'Your partner has joined the chat',
                'timestamp': datetime.utcnow().isoformat()
            })
    
    async def user_left(self, event):
        """Handle user left event."""
        if event['session_id'] != self.session_id:
            await self.send_json({
                'type': 'system',
                'message': 'Your partner has left the chat',
                'timestamp': datetime.utcnow().isoformat()
            })
    
    async def chat_message(self, event):
        """Handle chat message relay."""
        is_own_message = event['sender_id'] == self.session_id
        
        await self.send_json({
            'type': 'message',
            'content': event['content'],
            'is_own': is_own_message,
            'timestamp': event['timestamp']
        })
    
    async def typing_indicator(self, event):
        """Handle typing indicator."""
        if event['sender_id'] != self.session_id:
            await self.send_json({
                'type': 'typing',
                'is_typing': event['is_typing']
            })
    
    async def send_json(self, data):
        """Helper to send JSON data."""
        await self.send(text_data=json.dumps(data))
