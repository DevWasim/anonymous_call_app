"""
Core utilities for the application.
Includes Redis operations, rate limiting, and helper functions.
"""

import json
import uuid
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import redis.asyncio as aioredis
from django.conf import settings

logger = logging.getLogger(__name__)


class RedisManager:
    """
    Async Redis manager for all Redis operations.
    Handles connection pooling and provides typed methods.
    """
    
    _instance = None
    _pool = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    async def get_connection(self) -> aioredis.Redis:
        """Get Redis connection from pool."""
        if self._pool is None:
            self._pool = aioredis.ConnectionPool.from_url(
                settings.REDIS_URL,
                max_connections=50,
                decode_responses=True
            )
        return aioredis.Redis(connection_pool=self._pool)
    
    async def close(self):
        """Close the connection pool."""
        if self._pool:
            await self._pool.disconnect()
            self._pool = None


class RateLimiter:
    """
    Redis-based rate limiter for connections and messages.
    """
    
    def __init__(self):
        self.redis_manager = RedisManager()
        self.config = settings.RATE_LIMIT_CONFIG
    
    async def check_connection_rate(self, client_ip: str) -> bool:
        """
        Check if connection is within rate limit.
        Returns True if allowed, False if rate limited.
        """
        redis = await self.redis_manager.get_connection()
        key = f"rate:conn:{client_ip}"
        
        try:
            current = await redis.incr(key)
            if current == 1:
                await redis.expire(key, 60)  # 1 minute window
            
            return current <= self.config['CONNECTIONS_PER_MINUTE']
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            return True  # Allow on error
    
    async def check_message_rate(self, session_id: str) -> bool:
        """
        Check if message is within rate limit.
        Returns True if allowed, False if rate limited.
        """
        redis = await self.redis_manager.get_connection()
        key = f"rate:msg:{session_id}"
        
        try:
            current = await redis.incr(key)
            if current == 1:
                await redis.expire(key, 60)  # 1 minute window
            
            return current <= self.config['MESSAGES_PER_MINUTE']
        except Exception as e:
            logger.error(f"Message rate limit check failed: {e}")
            return True


class BanManager:
    """
    Manages user bans using Redis for active bans and MySQL for records.
    """
    
    def __init__(self):
        self.redis_manager = RedisManager()
    
    async def is_banned(self, identifier: str) -> bool:
        """
        Check if an identifier (IP or fingerprint) is banned.
        Uses Redis for fast lookups (ban:{hash}).
        """
        redis = await self.redis_manager.get_connection()
        key = f"ban:{identifier}"
        
        try:
            return await redis.exists(key) > 0
        except Exception as e:
            logger.error(f"Ban check failed: {e}")
            return False
    
    async def add_ban(
        self, 
        identifier: str, 
        reason: str,
        duration_hours: Optional[int] = None
    ) -> bool:
        """
        Add a ban to Redis (ban:{hash}).
        """
        redis = await self.redis_manager.get_connection()
        key = f"ban:{identifier}"
        
        try:
            ban_data = {
                'reason': reason,
                'created_at': datetime.utcnow().isoformat(),
                'expires_at': None
            }
            
            if duration_hours:
                ban_data['expires_at'] = (
                    datetime.utcnow() + timedelta(hours=duration_hours)
                ).isoformat()
                await redis.setex(key, duration_hours * 3600, json.dumps(ban_data))
            else:
                await redis.set(key, json.dumps(ban_data))
            
            return True
        except Exception as e:
            logger.error(f"Add ban failed: {e}")
            return False
    
    async def remove_ban(self, identifier: str) -> bool:
        """
        Remove a ban from Redis.
        """
        redis = await self.redis_manager.get_connection()
        key = f"ban:{identifier}"
        
        try:
            await redis.delete(key)
            return True
        except Exception as e:
            logger.error(f"Remove ban failed: {e}")
            return False


class SessionManager:
    """
    Manages user sessions and provides admin control operations.
    Handles session metadata, cleanup, and forced disconnections.
    """
    
    def __init__(self):
        self.redis_manager = RedisManager()
    
    async def get_session_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Get session metadata from Redis.
        Returns session data or None if not found.
        """
        redis = await self.redis_manager.get_connection()
        key = f"session:{session_id}"
        
        try:
            data = await redis.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Failed to get session info: {e}")
            return None
    
    async def set_session_info(
        self, 
        session_id: str, 
        mode: str, 
        ip_address: str,
        room_id: Optional[str] = None,
        channel_name: Optional[str] = None
    ) -> bool:
        """
        Store session metadata in Redis.
        """
        redis = await self.redis_manager.get_connection()
        key = f"session:{session_id}"
        
        try:
            session_data = {
                'session_id': session_id,
                'mode': mode,
                'ip_address': ip_address,
                'room_id': room_id,
                'channel_name': channel_name,
                'connected_at': datetime.utcnow().isoformat()
            }
            
            await redis.setex(key, 3600, json.dumps(session_data))  # 1 hour TTL
            return True
        except Exception as e:
            logger.error(f"Failed to set session info: {e}")
            return False
    
    async def cleanup_session(self, session_id: str) -> Dict[str, Any]:
        """
        Force cleanup a session.
        Removes from queue, room, and decrements counters.
        Returns cleanup report.
        """
        redis = await self.redis_manager.get_connection()
        report = {
            'session_id': session_id,
            'removed_from_queue': False,
            'removed_from_room': False,
            'room_id': None,
            'counters_updated': False
        }
        
        try:
            # Get session info
            session_info = await self.get_session_info(session_id)
            
            if session_info:
                mode = session_info.get('mode')
                room_id = session_info.get('room_id')
                
                # Remove from queue if present
                if mode:
                    for queue_mode in ['video', 'audio', 'text']:
                        removed = await redis.lrem(f'queue:{queue_mode}', 0, session_id)
                        if removed > 0:
                            report['removed_from_queue'] = True
                            logger.info(f"Removed {session_id} from {queue_mode} queue")
                
                # Handle room cleanup
                if room_id:
                    room_key = f"room:{room_id}"
                    room_data = await redis.get(room_key)
                    
                    if room_data:
                        room_info = json.loads(room_data)
                        participants = room_info.get('participants', [])
                        
                        if session_id in participants:
                            participants.remove(session_id)
                            
                            # If room now empty, delete it
                            if not participants:
                                await redis.delete(room_key)
                                # Decrement active rooms
                                await redis.decr('active_rooms_counter')
                                logger.info(f"Deleted empty room {room_id}")
                            else:
                                # Update room with remaining participants
                                room_info['participants'] = participants
                                await redis.set(room_key, json.dumps(room_info))
                            
                            report['removed_from_room'] = True
                            report['room_id'] = room_id
                
                # Delete session metadata
                await redis.delete(f"session:{session_id}")
                
                # Decrement online users
                count = await redis.decr('online_users_counter')
                if count < 0:
                    await redis.set('online_users_counter', 0)
                
                report['counters_updated'] = True
                
                logger.info(f"Session {session_id} cleanup complete: {report}")
            else:
                logger.warning(f"Session {session_id} not found in Redis")
            
        except Exception as e:
            logger.error(f"Failed to cleanup session {session_id}: {e}")
        
        return report
    
    async def get_active_sessions(self) -> List[Dict[str, Any]]:
        """
        Get all active sessions from Redis.
        Returns list of session metadata.
        """
        redis = await self.redis_manager.get_connection()
        sessions = []
        
        try:
            # Scan for session keys
            cursor = 0
            while True:
                cursor, keys = await redis.scan(cursor, match='session:*', count=100)
                
                for key in keys:
                    data = await redis.get(key)
                    if data:
                        try:
                            session_info = json.loads(data)
                            sessions.append(session_info)
                        except json.JSONDecodeError:
                            logger.warning(f"Invalid session data for key {key}")
                
                if cursor == 0:
                    break
            
            logger.info(f"Retrieved {len(sessions)} active sessions")
        except Exception as e:
            logger.error(f"Failed to get active sessions: {e}")
        
        return sessions
    
    async def get_active_rooms(self) -> List[Dict[str, Any]]:
        """
        Get all active rooms from Redis.
        Returns list of room metadata.
        """
        redis = await self.redis_manager.get_connection()
        rooms = []
        
        try:
            # Scan for room keys
            cursor = 0
            while True:
                cursor, keys = await redis.scan(cursor, match='room:*', count=100)
                
                for key in keys:
                    data = await redis.get(key)
                    if data:
                        try:
                            room_info = json.loads(data)
                            room_info['room_id'] = key.split(':')[1]
                            rooms.append(room_info)
                        except json.JSONDecodeError:
                            logger.warning(f"Invalid room data for key {key}")
                
                if cursor == 0:
                    break
            
            logger.info(f"Retrieved {len(rooms)} active rooms")
        except Exception as e:
            logger.error(f"Failed to get active rooms: {e}")
        
        return rooms
    
    async def store_chat_message(
        self,
        room_id: str,
        sender_id: str,
        content: str,
        timestamp: str
    ) -> bool:
        """
        Store chat message in Redis ring buffer for admin review.
        Messages have 15-minute TTL and are auto-deleted.
        
        Args:
            room_id: Room ID
            sender_id: Session ID of sender
            content: Message content (already sanitized)
            timestamp: ISO timestamp
            
        Returns:
            bool: Success status
        """
        redis = await self.redis_manager.get_connection()
        key = f"session_chat:{room_id}"
        
        try:
            message_data = json.dumps({
                'sender_id': sender_id,
                'content': content,
                'timestamp': timestamp
            })
            
            # Add to list (ring buffer)
            await redis.lpush(key, message_data)
            
            # Trim to keep only last 100 messages
            await redis.ltrim(key, 0, 99)
            
            # Set TTL of 15 minutes (900 seconds)
            await redis.expire(key, 900)
            
            return True
        except Exception as e:
            logger.error(f"Failed to store chat message: {e}")
            return False
    
    async def get_recent_messages(
        self,
        room_id: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get recent chat messages for admin review.
        
        Args:
            room_id: Room ID
            limit: Maximum number of messages to return
            
        Returns:
            list: List of message dictionaries
        """
        redis = await self.redis_manager.get_connection()
        key = f"session_chat:{room_id}"
        messages = []
        
        try:
            # Get messages (most recent first)
            raw_messages = await redis.lrange(key, 0, limit - 1)
            
            for msg_json in raw_messages:
                try:
                    msg = json.loads(msg_json)
                    messages.append(msg)
                except json.JSONDecodeError:
                    logger.warning(f"Invalid message JSON: {msg_json}")
            
            # Reverse to get chronological order (oldest first)
            messages.reverse()
            
        except Exception as e:
            logger.error(f"Failed to get recent messages: {e}")
        
        return messages
    
    async def get_session_context(self, session_id: str) -> Dict[str, Any]:
        """
        Get comprehensive session data for moderation.
        Includes session info, room info, observers, etc.
        
        Args:
            session_id: Session ID
            
        Returns:
            dict: Session context
        """
        redis = await self.redis_manager.get_connection()
        context = {
            'session_id': session_id,
            'session_info': None,
            'room_info': None,
            'recent_messages': [],
            'is_being_observed': False,
            'observers': []
        }
        
        try:
            # Get session info
            session_info = await self.get_session_info(session_id)
            context['session_info'] = session_info
            
            if session_info:
                # Get room info if in a room
                room_id = session_info.get('room_id')
                if room_id:
                    room_key = f"room:{room_id}"
                    room_data = await redis.get(room_key)
                    if room_data:
                        context['room_info'] = json.loads(room_data)
                    
                    # Get recent messages
                    context['recent_messages'] = await self.get_recent_messages(room_id, limit=50)
                
                # Check if being observed
                observer_key = f"observer:{session_id}"
                observer_ids = await redis.smembers(observer_key)
                if observer_ids:
                    context['is_being_observed'] = True
                    context['observers'] = list(observer_ids)
        
        except Exception as e:
            logger.error(f"Failed to get session context: {e}")
        
        return context
    
    async def add_observer(self, session_id: str, admin_id: int) -> bool:
        """
        Mark session as being observed by admin.
        
        Args:
            session_id: Session being observed
            admin_id: Admin user ID
            
        Returns:
            bool: Success status
        """
        redis = await self.redis_manager.get_connection()
        key = f"observer:{session_id}"
        
        try:
            await redis.sadd(key, str(admin_id))
            # Set TTL of 2 hours
            await redis.expire(key, 7200)
            logger.info(f"Admin {admin_id} now observing session {session_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to add observer: {e}")
            return False
    
    async def remove_observer(self, session_id: str, admin_id: int) -> bool:
        """
        Remove admin observer from session.
        
        Args:
            session_id: Session being observed
            admin_id: Admin user ID
            
        Returns:
            bool: Success status
        """
        redis = await self.redis_manager.get_connection()
        key = f"observer:{session_id}"
        
        try:
            await redis.srem(key, str(admin_id))
            logger.info(f"Admin {admin_id} stopped observing session {session_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to remove observer: {e}")
            return False
    
    async def is_being_observed(self, session_id: str) -> bool:
        """
        Check if session has any admin observers.
        
        Args:
            session_id: Session ID
            
        Returns:
            bool: True if being observed
        """
        redis = await self.redis_manager.get_connection()
        key = f"observer:{session_id}"
        
        try:
            count = await redis.scard(key)
            return count > 0
        except Exception as e:
            logger.error(f"Failed to check observers: {e}")
            return False


class StatsManager:
    """
    Manages real-time statistics in Redis and broadcasts updates to admins.
    """
    
    def __init__(self):
        self.redis_manager = RedisManager()
    
    async def increment_online_users(self) -> int:
        """Increment online user count and notify admins."""
        redis = await self.redis_manager.get_connection()
        count = await redis.incr('online_users_counter')
        await self.notify_admin_stats()
        return count
    
    async def decrement_online_users(self) -> int:
        """Decrement online user count and notify admins."""
        redis = await self.redis_manager.get_connection()
        count = await redis.decr('online_users_counter')
        if count < 0:
            await redis.set('online_users_counter', 0)
            count = 0
        await self.notify_admin_stats()
        return count
    
    async def get_online_users(self) -> int:
        """Get current online user count."""
        redis = await self.redis_manager.get_connection()
        count = await redis.get('online_users_counter')
        return int(count) if count else 0
    
    async def increment_active_rooms(self) -> int:
        """Increment active room count and notify admins."""
        redis = await self.redis_manager.get_connection()
        count = await redis.incr('active_rooms_counter')
        await self.notify_admin_stats()
        return count
    
    async def decrement_active_rooms(self) -> int:
        """Decrement active room count and notify admins."""
        redis = await self.redis_manager.get_connection()
        count = await redis.decr('active_rooms_counter')
        if count < 0:
            await redis.set('active_rooms_counter', 0)
            count = 0
        await self.notify_admin_stats()
        return count
    
    async def get_active_rooms(self) -> int:
        """Get current active room count."""
        redis = await self.redis_manager.get_connection()
        count = await redis.get('active_rooms_counter')
        return int(count) if count else 0
    
    async def get_queue_sizes(self) -> Dict[str, int]:
        """Get queue sizes for all modes."""
        redis = await self.redis_manager.get_connection()
        modes = ['video', 'audio', 'text']
        sizes = {}
        
        for mode in modes:
            size = await redis.llen(f'queue:{mode}')
            sizes[mode] = size
        
        return sizes

    async def get_pending_reports_count(self) -> int:
        """Get pending reports count from Redis (or fallback to DB)."""
        redis = await self.redis_manager.get_connection()
        count = await redis.get('reports:pending')
        if count is not None:
            return int(count)
        
        # Fallback to DB query if Redis key missing, then sync it
        from apps.admin_panel.models import Report
        from django.db.models import Q
        from channels.db import database_sync_to_async
        
        @database_sync_to_async
        def count_pending():
            return Report.objects.filter(status='pending').count()
            
        db_count = await count_pending()
        await redis.set('reports:pending', db_count)
        return db_count

    async def get_all_stats(self) -> Dict[str, Any]:
        """Get all real-time statistics."""
        return {
            'online_users': await self.get_online_users(),
            'active_rooms': await self.get_active_rooms(),
            'queue_sizes': await self.get_queue_sizes(),
            'pending_reports': await self.get_pending_reports_count(),
            'timestamp': datetime.utcnow().isoformat()
        }

    async def notify_admin_stats(self):
        """Broadcast updated stats to all connected admin clients."""
        from channels.layers import get_channel_layer
        channel_layer = get_channel_layer()
        if not channel_layer:
            return

        try:
            stats = await self.get_all_stats()
            await channel_layer.group_send(
                "admin_stats",
                {
                    "type": "broadcast_stats",
                    "data": stats
                }
            )
        except Exception as e:
            logger.error(f"Failed to broadcast stats: {e}")


def generate_session_id() -> str:
    """Generate a unique session ID."""
    return str(uuid.uuid4())


def generate_room_id() -> str:
    """Generate a unique room ID."""
    return f"room_{uuid.uuid4().hex[:12]}"


def sanitize_message(message: str, max_length: int = 1000) -> str:
    """
    Sanitize user message for safety.
    Strips HTML and limits length.
    """
    import html
    
    # Escape HTML entities
    message = html.escape(message)
    
    # Limit length
    if len(message) > max_length:
        message = message[:max_length]
    
    return message.strip()


def validate_sdp(sdp: str) -> bool:
    """
    Basic validation for WebRTC SDP (Session Description Protocol).
    """
    if not sdp or not isinstance(sdp, str):
        return False
    
    # Check for required SDP fields
    required_fields = ['v=', 'o=', 's=', 't=', 'm=']
    return all(field in sdp for field in required_fields)


def validate_ice_candidate(candidate: dict) -> bool:
    """
    Validate ICE candidate structure.
    """
    if not isinstance(candidate, dict):
        return False
    
    required_keys = ['candidate', 'sdpMid', 'sdpMLineIndex']
    return all(key in candidate for key in required_keys)
