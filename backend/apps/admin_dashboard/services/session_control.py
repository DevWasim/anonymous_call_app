"""
Session Control Service - Admin operations on active sessions and rooms.
Uses Redis to control live sessions.
"""

import asyncio
import logging
from typing import Optional, Dict, Any

import redis.asyncio as redis
from django.conf import settings
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


class SessionControl:
    """
    Provides session and room control for admins.
    Operations are performed via Redis and channel layer.
    """
    
    SESSION_PREFIX = "session:"
    ROOM_PREFIX = "room:"
    VIDEOCALL_ROOM_PREFIX = "videocall:room:"
    QUEUE_PREFIX = "queue:"
    
    def __init__(self):
        self._pool: Optional[redis.Redis] = None
        self._lock = asyncio.Lock()
    
    async def get_redis(self) -> redis.Redis:
        """Get Redis connection."""
        if self._pool is None:
            async with self._lock:
                if self._pool is None:
                    redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379/0')
                    self._pool = redis.from_url(
                        redis_url,
                        encoding="utf-8",
                        decode_responses=True,
                    )
        return self._pool
    
    # ─────────────────────────────────────────────────────────────
    # Session Operations
    # ─────────────────────────────────────────────────────────────
    
    async def kick_session(self, session_id: str, reason: str = "Admin action") -> Dict[str, Any]:
        """
        Force disconnect a session.
        Sends disconnect signal via channel layer.
        """
        try:
            r = await self.get_redis()
            channel_layer = get_channel_layer()
            
            # Get session data
            session_key = f"{self.SESSION_PREFIX}{session_id}"
            session_data = await r.hgetall(session_key)
            
            if not session_data:
                return {'success': False, 'error': 'Session not found'}
            
            # Send disconnect signal to user's channel
            channel_name = session_data.get('channel_name')
            if channel_name:
                await channel_layer.send(channel_name, {
                    'type': 'admin.disconnect',
                    'reason': reason,
                })
            
            # Clean up session from Redis
            await r.delete(session_key)
            
            # Remove from any queue
            room_id = session_data.get('room_id')
            if room_id:
                await self.kill_room(room_id, reason)
            
            logger.info(f"Session kicked: {session_id[:16]}...")
            
            return {
                'success': True,
                'session_id': session_id[:16],
                'had_room': bool(room_id)
            }
            
        except Exception as e:
            logger.error(f"Failed to kick session: {e}")
            return {'success': False, 'error': str(e)}
    
    # ─────────────────────────────────────────────────────────────
    # Room Operations
    # ─────────────────────────────────────────────────────────────
    
    async def kill_room(self, room_id: str, reason: str = "Admin action") -> Dict[str, Any]:
        """
        Force terminate a room.
        Disconnects all users in the room.
        """
        try:
            r = await self.get_redis()
            channel_layer = get_channel_layer()
            
            # Check different room key patterns
            room_keys = [
                f"{self.ROOM_PREFIX}{room_id}",
                f"{self.ROOM_PREFIX}{room_id}:meta",
                f"{self.VIDEOCALL_ROOM_PREFIX}{room_id}",
            ]
            
            room_data = None
            actual_key = None
            
            for key in room_keys:
                room_data = await r.hgetall(key)
                if room_data:
                    actual_key = key
                    break
            
            if not room_data:
                return {'success': False, 'error': 'Room not found'}
            
            # Send disconnect to room group
            try:
                await channel_layer.group_send(
                    f"room_{room_id}",
                    {
                        'type': 'admin.room.killed',
                        'reason': reason,
                    }
                )
            except Exception:
                pass  # Group might not exist
            
            # Delete room from Redis
            await r.delete(actual_key)
            
            logger.info(f"Room killed: {room_id[:20]}...")
            
            return {
                'success': True,
                'room_id': room_id[:20],
            }
            
        except Exception as e:
            logger.error(f"Failed to kill room: {e}")
            return {'success': False, 'error': str(e)}
    
    # ─────────────────────────────────────────────────────────────
    # Queue Operations
    # ─────────────────────────────────────────────────────────────
    
    async def evict_from_queue(self, session_id: str, mode: str = "video") -> Dict[str, Any]:
        """
        Remove a user from the matchmaking queue.
        """
        try:
            r = await self.get_redis()
            
            # Check different queue patterns
            queue_keys = [
                f"{self.QUEUE_PREFIX}{mode}",
                "videocall:queue",
            ]
            
            removed = False
            for queue_key in queue_keys:
                # Get all queue items
                items = await r.lrange(queue_key, 0, -1)
                
                for item in items:
                    if session_id in item:
                        await r.lrem(queue_key, 1, item)
                        removed = True
                        break
                
                if removed:
                    break
            
            if removed:
                logger.info(f"Evicted from queue: {session_id[:16]}...")
                return {'success': True, 'session_id': session_id[:16]}
            else:
                return {'success': False, 'error': 'Session not found in queue'}
            
        except Exception as e:
            logger.error(f"Failed to evict from queue: {e}")
            return {'success': False, 'error': str(e)}
    
    # ─────────────────────────────────────────────────────────────
    # Broadcast Operations
    # ─────────────────────────────────────────────────────────────
    
    async def broadcast_system_message(self, message: str) -> Dict[str, Any]:
        """
        Broadcast a system message to all connected users.
        Use sparingly for maintenance notices.
        """
        try:
            channel_layer = get_channel_layer()
            
            await channel_layer.group_send(
                "global_broadcast",
                {
                    'type': 'system.message',
                    'message': message,
                }
            )
            
            logger.info(f"System broadcast sent: {message[:50]}...")
            return {'success': True}
            
        except Exception as e:
            logger.error(f"Failed to broadcast: {e}")
            return {'success': False, 'error': str(e)}


# Singleton instance
session_control = SessionControl()
