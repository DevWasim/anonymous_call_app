"""
VideoCallConsumer - Handles WebSocket connections for random video calls.
Manages matchmaking, WebRTC signaling, text chat, and media state.
"""

import json
import logging
import asyncio
from typing import Optional, Dict, Any

from channels.generic.websocket import AsyncWebsocketConsumer
from channels.exceptions import StopConsumer

# Use in-memory matchmaker for development (no Redis required)
# Switch to .matchmaking for production with Redis
from .matchmaking_memory import matchmaker

logger = logging.getLogger(__name__)


class VideoCallConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for one-to-one random video calls.
    
    Handles:
    - Queue-based matchmaking
    - WebRTC signaling (offer/answer/ICE)
    - Text chat (ephemeral)
    - Camera/mic toggle state sync
    - Skip/next functionality
    - Graceful disconnect & cleanup
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session_id: Optional[str] = None
        self.room_id: Optional[str] = None
        self.peer_channel: Optional[str] = None
        self.is_initiator: bool = False
        self.camera_on: bool = True
        self.mic_on: bool = True
        self._cleanup_done: bool = False
    
    # ─────────────────────────────────────────────────────────────
    # Connection Lifecycle
    # ─────────────────────────────────────────────────────────────
    
    async def connect(self):
        """Handle WebSocket connection."""
        # Extract session_id from query params
        query_string = self.scope.get('query_string', b'').decode()
        params = dict(p.split('=') for p in query_string.split('&') if '=' in p)
        self.session_id = params.get('session_id')
        
        if not self.session_id:
            await self.close(code=4001)
            return
        
        await self.accept()
        
        # Register online
        await matchmaker.register_user(self.session_id)
        
        # Send connected confirmation
        await self.send_json({
            'type': 'connected',
            'session_id': self.session_id
        })
        
        logger.info(f"User connected: {self.session_id}")
    
    async def disconnect(self, code):
        """Handle WebSocket disconnection."""
        if self._cleanup_done:
            return
        
        self._cleanup_done = True
        
        if self.session_id:
            try:
                # Cleanup and notify peer
                result = await matchmaker.cleanup_user(self.session_id)
                
                if result:
                    room_id, peer_id = result
                    # Notify peer of disconnection
                    await self._notify_peer_disconnect(peer_id)
                
                await matchmaker.unregister_user(self.session_id)
                
            except Exception as e:
                logger.error(f"Disconnect cleanup error: {e}")
        
        logger.info(f"User disconnected: {self.session_id}")
    
    async def _notify_peer_disconnect(self, peer_id: str):
        """Notify peer that we disconnected and re-queue them."""
        try:
            await self.channel_layer.send(
                self.peer_channel,
                {
                    'type': 'peer.disconnected',
                    'reason': 'peer_left'
                }
            )
        except Exception as e:
            logger.error(f"Failed to notify peer: {e}")
    
    # ─────────────────────────────────────────────────────────────
    # Message Routing
    # ─────────────────────────────────────────────────────────────
    
    async def receive(self, text_data):
        """Route incoming messages."""
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send_error("Invalid JSON")
            return
        
        msg_type = data.get('type')
        
        handlers = {
            'join_queue': self.handle_join_queue,
            'leave_queue': self.handle_leave_queue,
            'webrtc_offer': self.handle_webrtc_offer,
            'webrtc_answer': self.handle_webrtc_answer,
            'webrtc_ice_candidate': self.handle_webrtc_ice,
            'toggle_camera': self.handle_toggle_camera,
            'toggle_mic': self.handle_toggle_mic,
            'chat_message': self.handle_chat_message,
            'typing': self.handle_typing,
            'next': self.handle_next,
            'disconnect_call': self.handle_disconnect_call,
        }
        
        handler = handlers.get(msg_type)
        if handler:
            try:
                await handler(data)
            except Exception as e:
                logger.error(f"Handler error [{msg_type}]: {e}")
                await self.send_error(f"Error processing {msg_type}")
        else:
            await self.send_error(f"Unknown message type: {msg_type}")
    
    # ─────────────────────────────────────────────────────────────
    # Matchmaking Handlers
    # ─────────────────────────────────────────────────────────────
    
    async def handle_join_queue(self, data: dict):
        """Handle join queue request."""
        # Already in room?
        if self.room_id:
            await self.send_json({
                'type': 'error',
                'message': 'Already in a call'
            })
            return
        
        await self.send_json({'type': 'searching'})
        
        # Try to find a match
        result = await matchmaker.join_queue(self.session_id, self.channel_name)
        
        if result and result.get('matched'):
            # Got matched immediately
            self.room_id = result['room_id']
            self.peer_channel = result['peer_channel']
            self.is_initiator = result['is_initiator']
            
            # Notify self
            await self.send_json({
                'type': 'matched',
                'room_id': self.room_id,
                'is_initiator': self.is_initiator
            })
            
            # Notify peer
            await self.channel_layer.send(
                self.peer_channel,
                {
                    'type': 'peer.matched',
                    'room_id': self.room_id,
                    'peer_channel': self.channel_name,
                    'is_initiator': False
                }
            )
        else:
            # Queued, waiting for match
            await self.send_json({'type': 'queued'})
    
    async def handle_leave_queue(self, data: dict):
        """Handle leave queue request."""
        await matchmaker.leave_queue(self.session_id)
        await self.send_json({'type': 'left_queue'})
    
    # ─────────────────────────────────────────────────────────────
    # WebRTC Signaling Handlers
    # ─────────────────────────────────────────────────────────────
    
    async def handle_webrtc_offer(self, data: dict):
        """Relay SDP offer to peer."""
        if not self.room_id or not self.peer_channel:
            await self.send_error("Not in a call")
            return
        
        sdp = data.get('sdp')
        if not sdp:
            await self.send_error("Missing SDP")
            return
        
        await self.channel_layer.send(
            self.peer_channel,
            {
                'type': 'webrtc.offer',
                'sdp': sdp
            }
        )
    
    async def handle_webrtc_answer(self, data: dict):
        """Relay SDP answer to peer."""
        if not self.room_id or not self.peer_channel:
            await self.send_error("Not in a call")
            return
        
        sdp = data.get('sdp')
        if not sdp:
            await self.send_error("Missing SDP")
            return
        
        await self.channel_layer.send(
            self.peer_channel,
            {
                'type': 'webrtc.answer',
                'sdp': sdp
            }
        )
    
    async def handle_webrtc_ice(self, data: dict):
        """Relay ICE candidate to peer."""
        if not self.room_id:
            # Buffer ICE candidates if peer not ready
            candidate = data.get('candidate')
            if candidate and self.session_id:
                room_id = await matchmaker.get_user_room(self.session_id)
                if room_id:
                    await matchmaker.buffer_ice_candidate(room_id, self.session_id, candidate)
            return
        
        if not self.peer_channel:
            return
        
        candidate = data.get('candidate')
        if candidate:
            await self.channel_layer.send(
                self.peer_channel,
                {
                    'type': 'webrtc.ice',
                    'candidate': candidate
                }
            )
    
    # ─────────────────────────────────────────────────────────────
    # Media State Handlers
    # ─────────────────────────────────────────────────────────────
    
    async def handle_toggle_camera(self, data: dict):
        """Handle camera toggle and notify peer."""
        self.camera_on = data.get('enabled', not self.camera_on)
        
        if self.peer_channel:
            await self.channel_layer.send(
                self.peer_channel,
                {
                    'type': 'peer.camera.toggle',
                    'enabled': self.camera_on
                }
            )
    
    async def handle_toggle_mic(self, data: dict):
        """Handle mic toggle and notify peer."""
        self.mic_on = data.get('enabled', not self.mic_on)
        
        if self.peer_channel:
            await self.channel_layer.send(
                self.peer_channel,
                {
                    'type': 'peer.mic.toggle',
                    'enabled': self.mic_on
                }
            )
    
    # ─────────────────────────────────────────────────────────────
    # Chat Handlers
    # ─────────────────────────────────────────────────────────────
    
    async def handle_chat_message(self, data: dict):
        """Relay chat message to peer."""
        if not self.peer_channel:
            return
        
        message = data.get('message', '').strip()
        if not message or len(message) > 1000:
            return
        
        await self.channel_layer.send(
            self.peer_channel,
            {
                'type': 'chat.message',
                'message': message
            }
        )
    
    async def handle_typing(self, data: dict):
        """Relay typing indicator to peer."""
        if not self.peer_channel:
            return
        
        await self.channel_layer.send(
            self.peer_channel,
            {
                'type': 'chat.typing',
                'is_typing': data.get('is_typing', True)
            }
        )
    
    # ─────────────────────────────────────────────────────────────
    # Call Control Handlers
    # ─────────────────────────────────────────────────────────────
    
    async def handle_next(self, data: dict):
        """Handle skip/next request."""
        if self.room_id:
            # Notify peer
            if self.peer_channel:
                await self.channel_layer.send(
                    self.peer_channel,
                    {
                        'type': 'peer.skipped',
                    }
                )
            
            # Cleanup current room
            await matchmaker.destroy_room(self.room_id)
            self.room_id = None
            self.peer_channel = None
            self.is_initiator = False
        
        # Remove from queue if there
        await matchmaker.leave_queue(self.session_id)
        
        # Re-enter queue
        await self.send_json({'type': 'searching'})
        
        result = await matchmaker.join_queue(self.session_id, self.channel_name)
        
        if result and result.get('matched'):
            self.room_id = result['room_id']
            self.peer_channel = result['peer_channel']
            self.is_initiator = result['is_initiator']
            
            await self.send_json({
                'type': 'matched',
                'room_id': self.room_id,
                'is_initiator': self.is_initiator
            })
            
            await self.channel_layer.send(
                self.peer_channel,
                {
                    'type': 'peer.matched',
                    'room_id': self.room_id,
                    'peer_channel': self.channel_name,
                    'is_initiator': False
                }
            )
        else:
            await self.send_json({'type': 'queued'})
    
    async def handle_disconnect_call(self, data: dict):
        """Handle intentional call disconnect."""
        if self.room_id:
            if self.peer_channel:
                await self.channel_layer.send(
                    self.peer_channel,
                    {
                        'type': 'peer.disconnected',
                        'reason': 'call_ended'
                    }
                )
            
            await matchmaker.destroy_room(self.room_id)
            self.room_id = None
            self.peer_channel = None
        
        await matchmaker.leave_queue(self.session_id)
        await self.send_json({'type': 'disconnected'})
    
    # ─────────────────────────────────────────────────────────────
    # Channel Layer Event Handlers
    # ─────────────────────────────────────────────────────────────
    
    async def peer_matched(self, event):
        """Handle being matched by another user."""
        self.room_id = event['room_id']
        self.peer_channel = event['peer_channel']
        self.is_initiator = event['is_initiator']
        
        await self.send_json({
            'type': 'matched',
            'room_id': self.room_id,
            'is_initiator': self.is_initiator
        })
        
        # Send buffered ICE candidates if any
        if self.room_id and self.peer_channel:
            peer_id = await matchmaker.get_peer_in_room(self.room_id, self.session_id)
            if peer_id:
                buffered = await matchmaker.get_buffered_ice_candidates(self.room_id, peer_id)
                for candidate in buffered:
                    await self.send_json({
                        'type': 'webrtc_ice_candidate',
                        'candidate': candidate
                    })
    
    async def peer_disconnected(self, event):
        """Handle peer disconnection."""
        reason = event.get('reason', 'unknown')
        
        await self.send_json({
            'type': 'peer_disconnected',
            'reason': reason
        })
        
        # Clear room state
        self.room_id = None
        self.peer_channel = None
        self.is_initiator = False
    
    async def peer_skipped(self, event):
        """Handle being skipped by peer."""
        await self.send_json({
            'type': 'peer_skipped'
        })
        
        # Clear room state
        old_room = self.room_id
        self.room_id = None
        self.peer_channel = None
        self.is_initiator = False
        
        # Auto re-queue the skipped user
        await self.send_json({'type': 'searching'})
        
        result = await matchmaker.join_queue(self.session_id, self.channel_name)
        
        if result and result.get('matched'):
            self.room_id = result['room_id']
            self.peer_channel = result['peer_channel']
            self.is_initiator = result['is_initiator']
            
            await self.send_json({
                'type': 'matched',
                'room_id': self.room_id,
                'is_initiator': self.is_initiator
            })
            
            await self.channel_layer.send(
                self.peer_channel,
                {
                    'type': 'peer.matched',
                    'room_id': self.room_id,
                    'peer_channel': self.channel_name,
                    'is_initiator': False
                }
            )
        else:
            await self.send_json({'type': 'queued'})
    
    async def webrtc_offer(self, event):
        """Receive WebRTC offer from peer."""
        await self.send_json({
            'type': 'webrtc_offer',
            'sdp': event['sdp']
        })
    
    async def webrtc_answer(self, event):
        """Receive WebRTC answer from peer."""
        await self.send_json({
            'type': 'webrtc_answer',
            'sdp': event['sdp']
        })
    
    async def webrtc_ice(self, event):
        """Receive ICE candidate from peer."""
        await self.send_json({
            'type': 'webrtc_ice_candidate',
            'candidate': event['candidate']
        })
    
    async def peer_camera_toggle(self, event):
        """Receive camera toggle from peer."""
        await self.send_json({
            'type': 'peer_camera_toggle',
            'enabled': event['enabled']
        })
    
    async def peer_mic_toggle(self, event):
        """Receive mic toggle from peer."""
        await self.send_json({
            'type': 'peer_mic_toggle',
            'enabled': event['enabled']
        })
    
    async def chat_message(self, event):
        """Receive chat message from peer."""
        await self.send_json({
            'type': 'chat_message',
            'message': event['message']
        })
    
    async def chat_typing(self, event):
        """Receive typing indicator from peer."""
        await self.send_json({
            'type': 'chat_typing',
            'is_typing': event['is_typing']
        })
    
    # ─────────────────────────────────────────────────────────────
    # Utilities
    # ─────────────────────────────────────────────────────────────
    
    async def send_json(self, data: dict):
        """Send JSON message."""
        await self.send(text_data=json.dumps(data))
    
    async def send_error(self, message: str):
        """Send error message."""
        await self.send_json({
            'type': 'error',
            'message': message
        })
