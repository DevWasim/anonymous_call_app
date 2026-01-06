"""
In-memory matchmaking utilities for development testing.
Used when Redis is not available.
"""

import asyncio
import json
import uuid
import time
import logging
from typing import Optional, Tuple, Dict, Any, List
from collections import deque

logger = logging.getLogger(__name__)


class InMemoryMatchmaker:
    """
    Simple in-memory matchmaker for development testing.
    NOT for production - use RedisMatchmaker instead.
    """
    
    def __init__(self):
        self._queue: deque = deque()  # [(session_id, channel_name, timestamp)]
        self._rooms: Dict[str, Dict] = {}  # room_id -> room_data
        self._user_rooms: Dict[str, str] = {}  # session_id -> room_id
        self._online_count: int = 0
        self._lock = asyncio.Lock()
    
    async def register_user(self, session_id: str) -> None:
        """Register user as online."""
        self._online_count += 1
    
    async def unregister_user(self, session_id: str) -> None:
        """Unregister user."""
        self._online_count = max(0, self._online_count - 1)
    
    async def get_online_count(self) -> int:
        """Get online user count."""
        return self._online_count
    
    # ─────────────────────────────────────────────────────────────
    # Matchmaking
    # ─────────────────────────────────────────────────────────────
    
    async def join_queue(self, session_id: str, channel_name: str) -> Optional[Dict[str, Any]]:
        """
        Attempt to join queue and find a match.
        Returns match data if matched, None if queued.
        """
        async with self._lock:
            # Remove from any existing room first
            await self._cleanup_user_internal(session_id)
            
            # Check if queue has someone waiting
            if self._queue:
                peer_data = self._queue.popleft()
                peer_session_id, peer_channel, _ = peer_data
                
                # Create room
                room_id = self._generate_room_id(session_id, peer_session_id)
                
                self._rooms[room_id] = {
                    'room_id': room_id,
                    'users': [session_id, peer_session_id],
                    'created_at': time.time(),
                    'state': 'active'
                }
                
                self._user_rooms[session_id] = room_id
                self._user_rooms[peer_session_id] = room_id
                
                return {
                    'matched': True,
                    'room_id': room_id,
                    'peer_session_id': peer_session_id,
                    'peer_channel': peer_channel,
                    'is_initiator': True
                }
            else:
                # No one waiting, add self to queue
                self._queue.append((session_id, channel_name, time.time()))
                return None
    
    async def leave_queue(self, session_id: str) -> bool:
        """Remove user from queue."""
        async with self._lock:
            for i, item in enumerate(self._queue):
                if item[0] == session_id:
                    del self._queue[i]
                    return True
            return False
    
    async def is_in_queue(self, session_id: str) -> bool:
        """Check if user is in queue."""
        return any(item[0] == session_id for item in self._queue)
    
    # ─────────────────────────────────────────────────────────────
    # Room Management
    # ─────────────────────────────────────────────────────────────
    
    def _generate_room_id(self, session1: str, session2: str) -> str:
        """Generate deterministic room ID."""
        combined = ''.join(sorted([session1, session2]))
        return f"room_{uuid.uuid5(uuid.NAMESPACE_DNS, combined).hex[:16]}"
    
    async def get_room(self, room_id: str) -> Optional[Dict[str, Any]]:
        """Get room data."""
        return self._rooms.get(room_id)
    
    async def destroy_room(self, room_id: str) -> Optional[list]:
        """Destroy room and return list of users that were in it."""
        if room_id not in self._rooms:
            return None
        
        room = self._rooms[room_id]
        users = room['users']
        
        # Clear user->room mappings
        for user_id in users:
            if user_id in self._user_rooms:
                del self._user_rooms[user_id]
        
        # Delete room
        del self._rooms[room_id]
        
        return users
    
    async def get_user_room(self, session_id: str) -> Optional[str]:
        """Get user's current room."""
        return self._user_rooms.get(session_id)
    
    async def get_peer_in_room(self, room_id: str, session_id: str) -> Optional[str]:
        """Get the peer's session_id in a room."""
        room = self._rooms.get(room_id)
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
        """Buffer ICE candidate - no-op in memory version."""
        pass
    
    async def get_buffered_ice_candidates(self, room_id: str, from_session: str) -> list:
        """Get and clear buffered ICE candidates."""
        return []
    
    # ─────────────────────────────────────────────────────────────
    # Cleanup
    # ─────────────────────────────────────────────────────────────
    
    async def _cleanup_user_internal(self, session_id: str) -> Optional[Tuple[str, str]]:
        """Internal cleanup without lock."""
        # Remove from queue
        self._queue = deque((s, c, t) for s, c, t in self._queue if s != session_id)
        
        # Get current room
        room_id = self._user_rooms.get(session_id)
        if not room_id:
            return None
        
        # Get peer before destroying
        peer_id = None
        room = self._rooms.get(room_id)
        if room:
            for user in room['users']:
                if user != session_id:
                    peer_id = user
                    break
        
        # Destroy room
        if room_id in self._rooms:
            del self._rooms[room_id]
        
        # Clear user mappings
        if session_id in self._user_rooms:
            del self._user_rooms[session_id]
        if peer_id and peer_id in self._user_rooms:
            del self._user_rooms[peer_id]
        
        if peer_id:
            return (room_id, peer_id)
        return None
    
    async def cleanup_user(self, session_id: str) -> Optional[Tuple[str, str]]:
        """Full cleanup for a user."""
        async with self._lock:
            return await self._cleanup_user_internal(session_id)


# Singleton instance
matchmaker = InMemoryMatchmaker()
