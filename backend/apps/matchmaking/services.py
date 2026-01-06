"""
Matchmaking service using Redis for queue management.
Handles user queuing, matching, and room creation.
"""

import json
import logging
import asyncio
from datetime import datetime
from typing import Optional, Tuple, Dict, Any
from apps.core.utils import RedisManager, generate_room_id, StatsManager

logger = logging.getLogger(__name__)


class MatchmakingService:
    """
    Redis-based matchmaking service.
    Manages queues for video, audio, and text chat modes.
    """
    
    MODES = ['video', 'audio', 'text']
    QUEUE_PREFIX = 'queue'
    USER_PREFIX = 'user'
    ROOM_PREFIX = 'room'
    
    def __init__(self):
        self.redis_manager = RedisManager()
        self.stats_manager = StatsManager()
    
    async def add_to_queue(
        self, 
        session_id: str, 
        mode: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Add a user to the matchmaking queue for the specified mode.
        
        Args:
            session_id: Unique session identifier
            mode: Chat mode (video, audio, text)
            metadata: Optional user metadata (e.g., preferences)
        
        Returns:
            True if successfully added, False otherwise
        """
        if mode not in self.MODES:
            logger.warning(f"Invalid mode: {mode}")
            return False
        
        redis = await self.redis_manager.get_connection()
        
        try:
            # Check if already in queue
            if await self._is_in_queue(session_id, mode):
                logger.info(f"Session {session_id} already in {mode} queue")
                return True
            
            # Store user data
            user_data = {
                'session_id': session_id,
                'mode': mode,
                'queued_at': datetime.utcnow().isoformat(),
                'metadata': metadata or {}
            }
            
            # Add to user index
            user_key = f"{self.USER_PREFIX}:{session_id}"
            await redis.hset(user_key, 'status', 'queued')
            await redis.hset(user_key, 'mode', mode)
            await redis.hset(user_key, 'data', json.dumps(user_data))
            await redis.expire(user_key, 3600)  # 1 hour TTL
            
            # Add to queue
            queue_key = f"{self.QUEUE_PREFIX}:{mode}"
            await redis.rpush(queue_key, session_id)
            
            logger.info(f"Session {session_id} added to {mode} queue")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add to queue: {e}")
            return False
    
    async def remove_from_queue(self, session_id: str, mode: Optional[str] = None) -> bool:
        """
        Remove a user from the matchmaking queue.
        
        Args:
            session_id: Unique session identifier
            mode: Optional specific mode to remove from
        
        Returns:
            True if removed, False otherwise
        """
        redis = await self.redis_manager.get_connection()
        
        try:
            # If mode not specified, check all modes
            modes_to_check = [mode] if mode else self.MODES
            
            for m in modes_to_check:
                queue_key = f"{self.QUEUE_PREFIX}:{m}"
                await redis.lrem(queue_key, 0, session_id)
            
            # Update user status
            user_key = f"{self.USER_PREFIX}:{session_id}"
            await redis.hset(user_key, 'status', 'idle')
            
            logger.info(f"Session {session_id} removed from queue")
            return True
            
        except Exception as e:
            logger.error(f"Failed to remove from queue: {e}")
            return False
    
    async def find_match(self, session_id: str, mode: str) -> Optional[str]:
        """
        Attempt to find a match for the given user.
        Uses atomic operations to prevent race conditions.
        
        Args:
            session_id: Unique session identifier
            mode: Chat mode
        
        Returns:
            Partner session ID if matched, None otherwise
        """
        if mode not in self.MODES:
            return None
        
        redis = await self.redis_manager.get_connection()
        queue_key = f"{self.QUEUE_PREFIX}:{mode}"
        
        try:
            # Atomic pop from queue
            while True:
                # Get first user in queue
                partner_id = await redis.lpop(queue_key)
                
                if not partner_id:
                    # Queue is empty, wait for match
                    return None
                
                # Skip if same user or user no longer valid
                if partner_id == session_id:
                    continue
                
                # Check if partner is still waiting
                partner_key = f"{self.USER_PREFIX}:{partner_id}"
                partner_status = await redis.hget(partner_key, 'status')
                
                if partner_status == 'queued':
                    # Found a valid match
                    logger.info(f"Match found: {session_id} <-> {partner_id}")
                    return partner_id
                
                # Partner no longer valid, continue looking
                continue
            
        except Exception as e:
            logger.error(f"Match finding failed: {e}")
            return None
    
    async def create_room(
        self, 
        user1_id: str, 
        user2_id: str, 
        mode: str
    ) -> Optional[str]:
        """
        Create a room for matched users.
        
        Args:
            user1_id: First user session ID
            user2_id: Second user session ID
            mode: Chat mode
        
        Returns:
            Room ID if created, None otherwise
        """
        redis = await self.redis_manager.get_connection()
        
        try:
            room_id = generate_room_id()
            room_key = f"{self.ROOM_PREFIX}:{room_id}"
            
            room_data = {
                'room_id': room_id,
                'mode': mode,
                'users': json.dumps([user1_id, user2_id]),
                'created_at': datetime.utcnow().isoformat(),
                'status': 'active'
            }
            
            # Create room
            await redis.hset(room_key, mapping=room_data)
            await redis.expire(room_key, 7200)  # 2 hour TTL
            
            # Update user statuses
            for user_id in [user1_id, user2_id]:
                user_key = f"{self.USER_PREFIX}:{user_id}"
                await redis.hset(user_key, 'status', 'in_room')
                await redis.hset(user_key, 'room_id', room_id)
            
            # Increment active rooms counter
            await self.stats_manager.increment_active_rooms()
            
            logger.info(f"Room {room_id} created for {user1_id} and {user2_id}")
            return room_id
            
        except Exception as e:
            logger.error(f"Room creation failed: {e}")
            return None
    
    async def close_room(self, room_id: str) -> bool:
        """
        Close a room and cleanup resources.
        
        Args:
            room_id: Room identifier
        
        Returns:
            True if closed, False otherwise
        """
        redis = await self.redis_manager.get_connection()
        room_key = f"{self.ROOM_PREFIX}:{room_id}"
        
        try:
            # Get room data before deletion
            room_data = await redis.hgetall(room_key)
            
            if not room_data:
                return False
            
            # Update user statuses
            users = json.loads(room_data.get('users', '[]'))
            for user_id in users:
                user_key = f"{self.USER_PREFIX}:{user_id}"
                await redis.hset(user_key, 'status', 'idle')
                await redis.hdel(user_key, 'room_id')
            
            # Mark room as closed
            await redis.hset(room_key, 'status', 'closed')
            await redis.hset(room_key, 'closed_at', datetime.utcnow().isoformat())
            await redis.expire(room_key, 300)  # Keep for 5 min for analytics
            
            # Decrement active rooms counter
            await self.stats_manager.decrement_active_rooms()
            
            logger.info(f"Room {room_id} closed")
            return True
            
        except Exception as e:
            logger.error(f"Room close failed: {e}")
            return False
    
    async def get_room_info(self, room_id: str) -> Optional[Dict[str, Any]]:
        """
        Get room information.
        
        Args:
            room_id: Room identifier
        
        Returns:
            Room data dict or None
        """
        redis = await self.redis_manager.get_connection()
        room_key = f"{self.ROOM_PREFIX}:{room_id}"
        
        try:
            room_data = await redis.hgetall(room_key)
            if room_data:
                room_data['users'] = json.loads(room_data.get('users', '[]'))
                return room_data
            return None
        except Exception as e:
            logger.error(f"Get room info failed: {e}")
            return None
    
    async def get_user_room(self, session_id: str) -> Optional[str]:
        """
        Get the room ID for a user.
        
        Args:
            session_id: User session ID
        
        Returns:
            Room ID or None
        """
        redis = await self.redis_manager.get_connection()
        user_key = f"{self.USER_PREFIX}:{session_id}"
        
        try:
            return await redis.hget(user_key, 'room_id')
        except Exception as e:
            logger.error(f"Get user room failed: {e}")
            return None
    
    async def get_partner_id(self, session_id: str, room_id: str) -> Optional[str]:
        """
        Get the partner's session ID in a room.
        
        Args:
            session_id: User's session ID
            room_id: Room ID
        
        Returns:
            Partner session ID or None
        """
        room_info = await self.get_room_info(room_id)
        
        if not room_info:
            return None
        
        users = room_info.get('users', [])
        for user_id in users:
            if user_id != session_id:
                return user_id
        
        return None
    
    async def cleanup_user(self, session_id: str):
        """
        Full cleanup for a disconnected user.
        Removes from queues and closes any active rooms.
        """
        redis = await self.redis_manager.get_connection()
        user_key = f"{self.USER_PREFIX}:{session_id}"
        
        try:
            # Get user data
            user_data = await redis.hgetall(user_key)
            
            if not user_data:
                return
            
            # Remove from any queues
            await self.remove_from_queue(session_id)
            
            # Close room if in one
            room_id = user_data.get('room_id')
            if room_id:
                await self.close_room(room_id)
            
            # Delete user data
            await redis.delete(user_key)
            
            logger.info(f"Cleaned up session {session_id}")
            
        except Exception as e:
            logger.error(f"User cleanup failed: {e}")
    
    async def _is_in_queue(self, session_id: str, mode: str) -> bool:
        """Check if user is already in a specific queue."""
        redis = await self.redis_manager.get_connection()
        user_key = f"{self.USER_PREFIX}:{session_id}"
        
        try:
            status = await redis.hget(user_key, 'status')
            current_mode = await redis.hget(user_key, 'mode')
            return status == 'queued' and current_mode == mode
        except:
            return False


class MatchmakingCoordinator:
    """
    Coordinates the matchmaking process.
    Handles matching logic and room setup.
    """
    
    def __init__(self):
        self.service = MatchmakingService()
    
    async def start_matching(
        self, 
        session_id: str, 
        mode: str,
        on_matched: callable
    ):
        """
        Start the matchmaking process for a user.
        
        Args:
            session_id: User session ID
            mode: Chat mode
            on_matched: Callback when match is found
        """
        # First check if we can match with someone in queue
        partner_id = await self.service.find_match(session_id, mode)
        
        if partner_id:
            # Found a match immediately
            room_id = await self.service.create_room(session_id, partner_id, mode)
            if room_id:
                await on_matched(session_id, partner_id, room_id)
                return
        
        # No match found, add to queue
        await self.service.add_to_queue(session_id, mode)
    
    async def cancel_matching(self, session_id: str) -> bool:
        """
        Cancel matchmaking for a user.
        """
        return await self.service.remove_from_queue(session_id)
    
    async def handle_skip(self, session_id: str, room_id: str, mode: str) -> bool:
        """
        Handle skip request - close current room and rejoin queue.
        
        Returns True if successfully re-queued.
        """
        # Close current room
        await self.service.close_room(room_id)
        
        # Rejoin queue
        return await self.service.add_to_queue(session_id, mode)
