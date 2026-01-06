"""
WebRTC Signaling WebSocket consumer.
Handles SDP offer/answer and ICE candidate exchange between peers.
"""

import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from apps.core.utils import validate_sdp, validate_ice_candidate, RateLimiter
from apps.matchmaking.services import MatchmakingService

logger = logging.getLogger(__name__)


class SignalingConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for WebRTC signaling.
    Relays SDP and ICE candidates between matched peers.
    """
    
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
            logger.warning("Signaling connection rejected: Missing room_id or session_id")
            await self.close(code=4001)
            return
        
        # Verify user is part of this room
        room_info = await self.service.get_room_info(self.room_id)
        
        if not room_info:
            logger.warning(f"Room {self.room_id} not found")
            await self.close(code=4004)
            return
        
        if self.session_id not in room_info.get('users', []):
            logger.warning(f"Session {self.session_id} not in room {self.room_id}")
            await self.close(code=4003)
            return
        
        # Accept connection and join room group
        await self.accept()
        await self.channel_layer.group_add(
            f"signaling_{self.room_id}",
            self.channel_name
        )
        
        # Notify that user is ready for signaling
        await self.channel_layer.group_send(
            f"signaling_{self.room_id}",
            {
                'type': 'peer_ready',
                'session_id': self.session_id
            }
        )
        
        logger.info(f"Signaling connection accepted: {self.session_id} in room {self.room_id}")
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection."""
        if self.room_id:
            # Notify partner
            await self.channel_layer.group_send(
                f"signaling_{self.room_id}",
                {
                    'type': 'peer_disconnected',
                    'session_id': self.session_id
                }
            )
            
            # Leave group
            await self.channel_layer.group_discard(
                f"signaling_{self.room_id}",
                self.channel_name
            )
            
            logger.info(f"Signaling disconnected: {self.session_id}")
    
    async def receive(self, text_data):
        """Handle incoming WebSocket messages."""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            # Rate limit check
            if not await self.rate_limiter.check_message_rate(self.session_id):
                await self.send_json({
                    'type': 'error',
                    'message': 'Rate limit exceeded'
                })
                return
            
            # Route message to handler
            handlers = {
                'offer': self.handle_offer,
                'answer': self.handle_answer,
                'ice-candidate': self.handle_ice_candidate,
                'media_state': self.handle_media_state,
                'hangup': self.handle_hangup,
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
            logger.error(f"Signaling error: {e}")
            await self.send_json({
                'type': 'error',
                'message': 'Server error'
            })
    
    async def handle_offer(self, data):
        """Handle WebRTC SDP offer."""
        sdp = data.get('sdp')
        
        if not sdp:
            await self.send_json({
                'type': 'error',
                'message': 'Missing SDP in offer'
            })
            return
        
        # Relay offer to peer
        await self.channel_layer.group_send(
            f"signaling_{self.room_id}",
            {
                'type': 'relay_offer',
                'sdp': sdp,
                'sender_id': self.session_id
            }
        )
        
        logger.debug(f"Offer relayed from {self.session_id}")
    
    async def handle_answer(self, data):
        """Handle WebRTC SDP answer."""
        sdp = data.get('sdp')
        
        if not sdp:
            await self.send_json({
                'type': 'error',
                'message': 'Missing SDP in answer'
            })
            return
        
        # Relay answer to peer
        await self.channel_layer.group_send(
            f"signaling_{self.room_id}",
            {
                'type': 'relay_answer',
                'sdp': sdp,
                'sender_id': self.session_id
            }
        )
        
        logger.debug(f"Answer relayed from {self.session_id}")
    
    async def handle_ice_candidate(self, data):
        """Handle ICE candidate."""
        candidate = data.get('candidate')
        
        if not candidate:
            # End of candidates
            await self.channel_layer.group_send(
                f"signaling_{self.room_id}",
                {
                    'type': 'relay_ice_complete',
                    'sender_id': self.session_id
                }
            )
            return
        
        # Relay ICE candidate to peer
        await self.channel_layer.group_send(
            f"signaling_{self.room_id}",
            {
                'type': 'relay_ice_candidate',
                'candidate': candidate,
                'sender_id': self.session_id
            }
        )
    
    async def handle_media_state(self, data):
        """Handle media state changes (mute/camera toggle)."""
        audio_enabled = data.get('audio')
        video_enabled = data.get('video')
        
        await self.channel_layer.group_send(
            f"signaling_{self.room_id}",
            {
                'type': 'relay_media_state',
                'audio': audio_enabled,
                'video': video_enabled,
                'sender_id': self.session_id
            }
        )
    
    async def handle_hangup(self, data):
        """Handle hangup request."""
        await self.channel_layer.group_send(
            f"signaling_{self.room_id}",
            {
                'type': 'relay_hangup',
                'sender_id': self.session_id
            }
        )
    
    # Channel layer event handlers
    
    async def peer_ready(self, event):
        """Handle peer ready event."""
        if event['session_id'] != self.session_id:
            await self.send_json({
                'type': 'peer_ready',
                'peer_id': event['session_id']
            })
    
    async def peer_disconnected(self, event):
        """Handle peer disconnected event."""
        if event['session_id'] != self.session_id:
            await self.send_json({
                'type': 'peer_disconnected'
            })
    
    async def relay_offer(self, event):
        """Relay SDP offer to peer."""
        if event['sender_id'] != self.session_id:
            await self.send_json({
                'type': 'offer',
                'sdp': event['sdp']
            })
    
    async def relay_answer(self, event):
        """Relay SDP answer to peer."""
        if event['sender_id'] != self.session_id:
            await self.send_json({
                'type': 'answer',
                'sdp': event['sdp']
            })
    
    async def relay_ice_candidate(self, event):
        """Relay ICE candidate to peer."""
        if event['sender_id'] != self.session_id:
            await self.send_json({
                'type': 'ice-candidate',
                'candidate': event['candidate']
            })
    
    async def relay_ice_complete(self, event):
        """Notify peer that ICE gathering is complete."""
        if event['sender_id'] != self.session_id:
            await self.send_json({
                'type': 'ice-complete'
            })
    
    async def relay_media_state(self, event):
        """Relay media state to peer."""
        if event['sender_id'] != self.session_id:
            await self.send_json({
                'type': 'media_state',
                'audio': event.get('audio'),
                'video': event.get('video')
            })
    
    async def relay_hangup(self, event):
        """Relay hangup to peer."""
        if event['sender_id'] != self.session_id:
            await self.send_json({
                'type': 'hangup'
            })
    
    async def send_json(self, data):
        """Helper to send JSON data."""
        await self.send(text_data=json.dumps(data))
