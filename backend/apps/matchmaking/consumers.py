"""
Matchmaking WebSocket consumer.
Handles user queuing and matching for all chat modes.
"""

import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from apps.core.utils import StatsManager, BanManager, RateLimiter
from .services import MatchmakingService, MatchmakingCoordinator

logger = logging.getLogger(__name__)


class MatchmakingConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for matchmaking.
    Handles queue join/leave and match notifications.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session_id = None
        self.mode = None
        self.room_id = None
        self.service = MatchmakingService()
        self.coordinator = MatchmakingCoordinator()
        self.stats_manager = StatsManager()
        self.ban_manager = BanManager()
        self.rate_limiter = RateLimiter()
    
    async def connect(self):
        """Handle WebSocket connection."""
        # Get session info from middleware
        self.session_id = self.scope.get('session_id')
        self.client_ip = self.scope.get('client_ip', '0.0.0.0')
        
        if not self.session_id:
            logger.warning("Connection rejected: No session ID")
            await self.close(code=4001)
            return
        
        # Check if banned
        if await self.ban_manager.is_banned(self.client_ip, 'ip'):
            logger.warning(f"Connection rejected: Banned IP {self.client_ip}")
            await self.close(code=4003)
            return
        
        # Accept connection
        await self.accept()
        
        # Increment online users
        await self.stats_manager.increment_online_users()
        
        # Send connection confirmation
        await self.send_json({
            'type': 'connected',
            'session_id': self.session_id
        })
        
        logger.info(f"Matchmaking connection accepted: {self.session_id}")
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection."""
        if self.session_id:
            # Cleanup user from queues and rooms
            await self.service.cleanup_user(self.session_id)
            
            # Decrement online users
            await self.stats_manager.decrement_online_users()
            
            # Notify partner if in room
            if self.room_id:
                await self.notify_partner_left()
            
            logger.info(f"Matchmaking disconnected: {self.session_id}")
    
    async def receive(self, text_data):
        """Handle incoming WebSocket messages."""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            # Rate limit check
            if not await self.rate_limiter.check_message_rate(self.session_id):
                await self.send_json({
                    'type': 'error',
                    'message': 'Rate limit exceeded. Please slow down.'
                })
                return
            
            # Route message to handler
            handlers = {
                'join_queue': self.handle_join_queue,
                'leave_queue': self.handle_leave_queue,
                'skip': self.handle_skip,
                'disconnect_room': self.handle_disconnect_room,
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
            logger.error(f"Error handling message: {e}")
            await self.send_json({
                'type': 'error',
                'message': 'Server error'
            })
    
    async def handle_join_queue(self, data):
        """Handle request to join matchmaking queue."""
        mode = data.get('mode')
        
        if mode not in ['video', 'audio', 'text']:
            await self.send_json({
                'type': 'error',
                'message': 'Invalid mode. Use video, audio, or text.'
            })
            return
        
        self.mode = mode
        
        # Send searching status
        await self.send_json({
            'type': 'status',
            'status': 'searching',
            'mode': mode
        })
        
        # Attempt to find match
        partner_id = await self.service.find_match(self.session_id, mode)
        
        if partner_id:
            # Found a match
            room_id = await self.service.create_room(
                self.session_id, 
                partner_id, 
                mode
            )
            
            if room_id:
                self.room_id = room_id
                
                # Add both users to channel group
                await self.channel_layer.group_add(room_id, self.channel_name)
                
                # Notify both users
                await self.channel_layer.group_send(
                    room_id,
                    {
                        'type': 'match_found',
                        'room_id': room_id,
                        'mode': mode
                    }
                )
                
                logger.info(f"Match created: {self.session_id} <-> {partner_id}")
        else:
            # Add to queue and wait
            await self.service.add_to_queue(self.session_id, mode)
            
            await self.send_json({
                'type': 'status',
                'status': 'queued',
                'mode': mode,
                'message': 'Waiting for a partner...'
            })
    
    async def handle_leave_queue(self, data):
        """Handle request to leave matchmaking queue."""
        if self.mode:
            await self.service.remove_from_queue(self.session_id, self.mode)
            self.mode = None
            
            await self.send_json({
                'type': 'status',
                'status': 'idle',
                'message': 'Left queue'
            })
    
    async def handle_skip(self, data):
        """Handle skip request - find new partner."""
        if not self.room_id:
            await self.send_json({
                'type': 'error',
                'message': 'Not in a room'
            })
            return
        
        # Notify partner
        await self.notify_partner_skipped()
        
        # Leave current room group
        await self.channel_layer.group_discard(self.room_id, self.channel_name)
        
        # Close current room
        await self.service.close_room(self.room_id)
        old_room = self.room_id
        self.room_id = None
        
        # Rejoin queue if mode is set
        if self.mode:
            await self.send_json({
                'type': 'status',
                'status': 'searching',
                'mode': self.mode
            })
            
            # Try to find new match
            partner_id = await self.service.find_match(self.session_id, self.mode)
            
            if partner_id:
                room_id = await self.service.create_room(
                    self.session_id,
                    partner_id,
                    self.mode
                )
                
                if room_id:
                    self.room_id = room_id
                    await self.channel_layer.group_add(room_id, self.channel_name)
                    
                    await self.channel_layer.group_send(
                        room_id,
                        {
                            'type': 'match_found',
                            'room_id': room_id,
                            'mode': self.mode
                        }
                    )
            else:
                await self.service.add_to_queue(self.session_id, self.mode)
                await self.send_json({
                    'type': 'status',
                    'status': 'queued',
                    'mode': self.mode
                })
    
    async def handle_disconnect_room(self, data):
        """Handle clean disconnect from room."""
        if self.room_id:
            # Notify partner
            await self.notify_partner_left()
            
            # Leave group
            await self.channel_layer.group_discard(self.room_id, self.channel_name)
            
            # Close room
            await self.service.close_room(self.room_id)
            self.room_id = None
            self.mode = None
            
            await self.send_json({
                'type': 'status',
                'status': 'idle',
                'message': 'Disconnected from room'
            })
    
    async def match_found(self, event):
        """Handle match found event from channel layer."""
        self.room_id = event['room_id']
        
        # Get partner info
        partner_id = await self.service.get_partner_id(
            self.session_id, 
            self.room_id
        )
        
        await self.send_json({
            'type': 'matched',
            'room_id': self.room_id,
            'mode': event['mode'],
            'is_initiator': self.session_id < partner_id  # Deterministic initiator
        })
    
    async def notify_partner_left(self):
        """Notify partner that user left."""
        if self.room_id:
            await self.channel_layer.group_send(
                self.room_id,
                {
                    'type': 'partner_left',
                    'session_id': self.session_id
                }
            )
    
    async def notify_partner_skipped(self):
        """Notify partner that user skipped."""
        if self.room_id:
            await self.channel_layer.group_send(
                self.room_id,
                {
                    'type': 'partner_skipped',
                    'session_id': self.session_id
                }
            )
    
    async def partner_left(self, event):
        """Handle partner left event."""
        if event['session_id'] != self.session_id:
            await self.send_json({
                'type': 'partner_disconnected',
                'message': 'Your partner has left'
            })
            
            # Leave room
            if self.room_id:
                await self.channel_layer.group_discard(self.room_id, self.channel_name)
                self.room_id = None
    
    async def partner_skipped(self, event):
        """Handle partner skipped event."""
        if event['session_id'] != self.session_id:
            await self.send_json({
                'type': 'partner_skipped',
                'message': 'Your partner skipped to find someone new'
            })
            
            # Leave room
            if self.room_id:
                await self.channel_layer.group_discard(self.room_id, self.channel_name)
                self.room_id = None
    
    async def send_json(self, data):
        """Helper to send JSON data."""
        await self.send(text_data=json.dumps(data))
