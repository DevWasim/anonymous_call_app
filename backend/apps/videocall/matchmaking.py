"""
Redis-based matchmaking utilities for video calls.
All state is ephemeral - no database persistence.
"""

import asyncio
import json
import uuid
import time
import logging
from typing import Optional, Tuple, Dict, Any

import redis.asyncio as redis
from django.conf import settings

logger = logging.getLogger(__name__)


class RedisMatchmaker:
    """
    Production-grade matchmaking with Redis.
    Handles queue management, room creation, and cleanup.
    """
    
    # Redis key prefixes
    QUEUE_KEY = "videocall:queue"
    ROOM_PREFIX = "videocall:room:"
    USER_ROOM_PREFIX = "videocall:user:"
    ONLINE_COUNTER = "videocall:online"
    ICE_BUFFER_PREFIX = "videocall:ice:"
    
    # TTLs
    ROOM_TTL = 3600  # 1 hour max room lifetime
    USER_TTL = 300   # 5 min user state TTL
    ICE_BUFFER_TTL = 60  # 1 min ICE candidate buffer
    
    def __init__(self):
        self._pool: Optional[redis.Redis] = None
        self._lock = asyncio.Lock()
    
    async def get_redis(self) -> redis.Redis:
        """Get or create Redis connection pool."""
        if self._pool is None:
            async with self._lock:
                if self._pool is None:
                    self._pool = redis.from_url(
                        settings.REDIS_URL,
                        encoding="utf-8",
                        decode_responses=True,
                        max_connections=50
                    )
        return self._pool
    
    async def close(self):
        """Close Redis connection."""
        if self._pool:
            await self._pool.close()
            self._pool = None
    
    # ─────────────────────────────────────────────────────────────
    # User Tracking
    # ─────────────────────────────────────────────────────────────
    
    async def register_user(self, session_id: str) -> None:
        """Register user as online."""
        r = await self.get_redis()
        await r.incr(self.ONLINE_COUNTER)
    
    async def unregister_user(self, session_id: str) -> None:
        """Unregister user."""
        r = await self.get_redis()
        await r.decr(self.ONLINE_COUNTER)
    
    async def get_online_count(self) -> int:
        """Get online user count."""
        r = await self.get_redis()
        count = await r.get(self.ONLINE_COUNTER)
        return int(count) if count else 0
    
    # ─────────────────────────────────────────────────────────────
    # Matchmaking
    # ─────────────────────────────────────────────────────────────
    
    async def join_queue(self, session_id: str, channel_name: str) -> Optional[Dict[str, Any]]:
        """
        Attempt to join queue and find a match.
        Returns match data if matched, None if queued.
        
        Uses atomic Lua script to prevent race conditions.
        """
        r = await self.get_redis()
        
        # Remove from any existing room first
        await self.cleanup_user(session_id)
        
        # Lua script for atomic match-or-queue
        lua_script = """
        local queue_key = KEYS[1]
        local session_id = ARGV[1]
        local channel_name = ARGV[2]
        local timestamp = ARGV[3]
        
        -- Check if queue has someone waiting
        local waiting = redis.call('LPOP', queue_key)
        
        if waiting then
            return waiting
        else
            -- No one waiting, add self to queue
            local user_data = cjson.encode({
                session_id = session_id,
                channel_name = channel_name,
                timestamp = timestamp
            })
            redis.call('RPUSH', queue_key, user_data)
            return nil
        end
        """
        
        try:
            result = await r.eval(
                lua_script,
                1,
                self.QUEUE_KEY,
                session_id,
                channel_name,
                str(time.time())
            )
            
            if result:
                # Found a match
                peer_data = json.loads(result)
                room_id = self._generate_room_id(session_id, peer_data['session_id'])
                
                # Create room
                await self._create_room(room_id, session_id, peer_data['session_id'])
                
                # Set user->room mappings
                await self._set_user_room(session_id, room_id)
                await self._set_user_room(peer_data['session_id'], room_id)
                
                return {
                    'matched': True,
                    'room_id': room_id,
                    'peer_session_id': peer_data['session_id'],
                    'peer_channel': peer_data['channel_name'],
                    'is_initiator': True  # Caller is initiator
                }
            else:
                return None  # Queued, waiting for match
                
        except Exception as e:
            logger.error(f"Matchmaking error: {e}")
            raise
    
    async def leave_queue(self, session_id: str) -> bool:
        """Remove user from queue."""
        r = await self.get_redis()
        
        # Get all queue items
        queue_items = await r.lrange(self.QUEUE_KEY, 0, -1)
        
        for item in queue_items:
            try:
                data = json.loads(item)
                if data.get('session_id') == session_id:
                    await r.lrem(self.QUEUE_KEY, 1, item)
                    return True
            except json.JSONDecodeError:
                continue
        
        return False
    
    async def is_in_queue(self, session_id: str) -> bool:
        """Check if user is in queue."""
        r = await self.get_redis()
        queue_items = await r.lrange(self.QUEUE_KEY, 0, -1)
        
        for item in queue_items:
            try:
                data = json.loads(item)
                if data.get('session_id') == session_id:
                    return True
            except json.JSONDecodeError:
                continue
        
        return False
    
    # ─────────────────────────────────────────────────────────────
    # Room Management
    # ─────────────────────────────────────────────────────────────
    
    def _generate_room_id(self, session1: str, session2: str) -> str:
        """Generate deterministic room ID."""
        combined = ''.join(sorted([session1, session2]))
        return f"room_{uuid.uuid5(uuid.NAMESPACE_DNS, combined).hex[:16]}"
    
    async def _create_room(self, room_id: str, user1: str, user2: str) -> None:
        """Create room in Redis."""
        r = await self.get_redis()
        room_key = f"{self.ROOM_PREFIX}{room_id}"
        
        room_data = {
            'room_id': room_id,
            'users': json.dumps([user1, user2]),
            'created_at': str(time.time()),
            'state': 'active'
        }
        
        await r.hset(room_key, mapping=room_data)
        await r.expire(room_key, self.ROOM_TTL)
    
    async def get_room(self, room_id: str) -> Optional[Dict[str, Any]]:
        """Get room data."""
        r = await self.get_redis()
        room_key = f"{self.ROOM_PREFIX}{room_id}"
        room_data = await r.hgetall(room_key)
        
        if not room_data:
            return None
        
        room_data['users'] = json.loads(room_data.get('users', '[]'))
        return room_data
    
    async def destroy_room(self, room_id: str) -> Optional[list]:
        """Destroy room and return list of users that were in it."""
        r = await self.get_redis()
        room_key = f"{self.ROOM_PREFIX}{room_id}"
        
        room_data = await r.hgetall(room_key)
        if not room_data:
            return None
        
        users = json.loads(room_data.get('users', '[]'))
        
        # Clear user->room mappings
        for user_id in users:
            user_key = f"{self.USER_ROOM_PREFIX}{user_id}"
            await r.delete(user_key)
        
        # Delete room
        await r.delete(room_key)
        
        # Delete ICE buffer
        await r.delete(f"{self.ICE_BUFFER_PREFIX}{room_id}")
        
        return users
    
    async def _set_user_room(self, session_id: str, room_id: str) -> None:
        """Set user's current room."""
        r = await self.get_redis()
        user_key = f"{self.USER_ROOM_PREFIX}{session_id}"
        await r.set(user_key, room_id, ex=self.USER_TTL)
    
    async def get_user_room(self, session_id: str) -> Optional[str]:
        """Get user's current room."""
        r = await self.get_redis()
        user_key = f"{self.USER_ROOM_PREFIX}{session_id}"
        return await r.get(user_key)
    
    async def get_peer_in_room(self, room_id: str, session_id: str) -> Optional[str]:
        """Get the peer's session_id in a room."""
        room = await self.get_room(room_id)
        if not room:
            return None
        
        users = room.get('users', [])
        for user in users:
            if user != session_id:
                return user
        return None
    
    # ─────────────────────────────────────────────────────────────
    # ICE Candidate Buffering
    # ─────────────────────────────────────────────────────────────
    
    async def buffer_ice_candidate(self, room_id: str, from_session: str, candidate: dict) -> None:
        """Buffer ICE candidate for late-arriving peer."""
        r = await self.get_redis()
        key = f"{self.ICE_BUFFER_PREFIX}{room_id}:{from_session}"
        
        await r.rpush(key, json.dumps(candidate))
        await r.expire(key, self.ICE_BUFFER_TTL)
    
    async def get_buffered_ice_candidates(self, room_id: str, from_session: str) -> list:
        """Get and clear buffered ICE candidates."""
        r = await self.get_redis()
        key = f"{self.ICE_BUFFER_PREFIX}{room_id}:{from_session}"
        
        candidates = await r.lrange(key, 0, -1)
        await r.delete(key)
        
        return [json.loads(c) for c in candidates]
    
    # ─────────────────────────────────────────────────────────────
    # Cleanup
    # ─────────────────────────────────────────────────────────────
    
    async def cleanup_user(self, session_id: str) -> Optional[Tuple[str, str]]:
        """
        Full cleanup for a user.
        Returns (room_id, peer_session_id) if was in a room, else None.
        """
        # Remove from queue
        await self.leave_queue(session_id)
        
        # Get current room
        room_id = await self.get_user_room(session_id)
        if not room_id:
            return None
        
        # Get peer before destroying
        peer_id = await self.get_peer_in_room(room_id, session_id)
        
        # Destroy room
        await self.destroy_room(room_id)
        
        if peer_id:
            return (room_id, peer_id)
        return None


# Singleton instance
matchmaker = RedisMatchmaker()
