"""
Redis Stats Service - Real-time statistics from Redis for admin dashboard.
Provides live counters, session tracking, and queue status.
"""

import asyncio
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta

import redis.asyncio as redis
from django.conf import settings

logger = logging.getLogger(__name__)


class RedisStatsService:
    """
    Provides real-time stats from Redis for admin dashboard.
    Read-only operations only.
    """
    
    # Key prefixes
    STATS_PREFIX = "stats:"
    SESSION_PREFIX = "session:"
    ROOM_PREFIX = "room:"
    BAN_PREFIX = "ban:"
    QUEUE_PREFIX = "queue:"
    
    def __init__(self):
        self._pool: Optional[redis.Redis] = None
        self._lock = asyncio.Lock()
    
    async def get_redis(self) -> redis.Redis:
        """Get or create Redis connection."""
        if self._pool is None:
            async with self._lock:
                if self._pool is None:
                    redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379/0')
                    self._pool = redis.from_url(
                        redis_url,
                        encoding="utf-8",
                        decode_responses=True,
                        max_connections=20
                    )
        return self._pool
    
    async def close(self):
        """Close Redis connection."""
        if self._pool:
            await self._pool.close()
            self._pool = None
    
    # ─────────────────────────────────────────────────────────────
    # Live Statistics
    # ─────────────────────────────────────────────────────────────
    
    async def get_live_stats(self) -> Dict[str, Any]:
        """Get all live statistics for dashboard."""
        try:
            r = await self.get_redis()
            
            # Fetch all stats in pipeline
            pipe = r.pipeline()
            
            # Online counts
            pipe.get(f"{self.STATS_PREFIX}online_total")
            pipe.get(f"{self.STATS_PREFIX}online:video")
            pipe.get(f"{self.STATS_PREFIX}online:audio")
            pipe.get(f"{self.STATS_PREFIX}online:text")
            
            # Room count
            pipe.get(f"{self.STATS_PREFIX}rooms_active")
            
            # Queue sizes
            pipe.llen(f"{self.QUEUE_PREFIX}video")
            pipe.llen(f"{self.QUEUE_PREFIX}audio")
            pipe.llen(f"{self.QUEUE_PREFIX}text")
            pipe.llen("videocall:queue")  # New video call queue
            
            # Daily counters
            pipe.get(f"{self.STATS_PREFIX}matches_today")
            pipe.get(f"{self.STATS_PREFIX}skips_today")
            pipe.get(f"{self.STATS_PREFIX}errors_today")
            
            results = await pipe.execute()
            
            return {
                'online_total': self._safe_int(results[0]),
                'online_video': self._safe_int(results[1]),
                'online_audio': self._safe_int(results[2]),
                'online_text': self._safe_int(results[3]),
                'rooms_active': self._safe_int(results[4]),
                'queue_video': self._safe_int(results[5]) + self._safe_int(results[8]),
                'queue_audio': self._safe_int(results[6]),
                'queue_text': self._safe_int(results[7]),
                'matches_today': self._safe_int(results[9]),
                'skips_today': self._safe_int(results[10]),
                'errors_today': self._safe_int(results[11]),
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get live stats: {e}")
            return self._empty_stats()
    
    def _safe_int(self, value) -> int:
        """Safely convert to int."""
        try:
            return int(value) if value else 0
        except (ValueError, TypeError):
            return 0
    
    def _empty_stats(self) -> Dict[str, Any]:
        """Return empty stats on error."""
        return {
            'online_total': 0,
            'online_video': 0,
            'online_audio': 0,
            'online_text': 0,
            'rooms_active': 0,
            'queue_video': 0,
            'queue_audio': 0,
            'queue_text': 0,
            'matches_today': 0,
            'skips_today': 0,
            'errors_today': 0,
            'timestamp': datetime.utcnow().isoformat(),
            'error': True
        }
    
    # ─────────────────────────────────────────────────────────────
    # Active Sessions
    # ─────────────────────────────────────────────────────────────
    
    async def get_active_sessions(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get list of active sessions with metadata.
        Returns hashed identifiers only - no sensitive data.
        """
        try:
            r = await self.get_redis()
            
            # Scan for session keys
            sessions = []
            cursor = 0
            
            while len(sessions) < limit:
                cursor, keys = await r.scan(
                    cursor=cursor,
                    match=f"{self.SESSION_PREFIX}*",
                    count=100
                )
                
                for key in keys:
                    if len(sessions) >= limit:
                        break
                    
                    session_data = await r.hgetall(key)
                    if session_data:
                        session_id = key.replace(self.SESSION_PREFIX, "")
                        sessions.append({
                            'session_hash': session_id[:16] + "...",  # Truncated for display
                            'mode': session_data.get('mode', 'unknown'),
                            'room_id': session_data.get('room_id', ''),
                            'connected_at': session_data.get('connected_at', ''),
                            'ip_hash': session_data.get('ip_hash', '')[:8] + "..." if session_data.get('ip_hash') else '',
                        })
                
                if cursor == 0:
                    break
            
            return sessions
            
        except Exception as e:
            logger.error(f"Failed to get active sessions: {e}")
            return []
    
    # ─────────────────────────────────────────────────────────────
    # Active Rooms
    # ─────────────────────────────────────────────────────────────
    
    async def get_active_rooms(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get list of active rooms."""
        try:
            r = await self.get_redis()
            
            rooms = []
            cursor = 0
            
            while len(rooms) < limit:
                cursor, keys = await r.scan(
                    cursor=cursor,
                    match=f"{self.ROOM_PREFIX}*:meta",
                    count=50
                )
                
                # Also check videocall rooms
                cursor2, keys2 = await r.scan(
                    cursor=0,
                    match="videocall:room:*",
                    count=50
                )
                keys.extend(keys2)
                
                for key in keys:
                    if len(rooms) >= limit:
                        break
                    
                    room_data = await r.hgetall(key)
                    if room_data:
                        rooms.append({
                            'room_id': room_data.get('room_id', key)[:20] + "...",
                            'mode': room_data.get('mode', 'video'),
                            'users_count': self._safe_int(room_data.get('users_count', 2)),
                            'created_at': room_data.get('created_at', ''),
                        })
                
                if cursor == 0:
                    break
            
            return rooms
            
        except Exception as e:
            logger.error(f"Failed to get active rooms: {e}")
            return []
    
    # ─────────────────────────────────────────────────────────────
    # System Health
    # ─────────────────────────────────────────────────────────────
    
    async def get_redis_health(self) -> Dict[str, Any]:
        """Get Redis connection health information."""
        try:
            r = await self.get_redis()
            
            # Ping Redis
            start = datetime.utcnow()
            await r.ping()
            latency_ms = (datetime.utcnow() - start).total_seconds() * 1000
            
            # Get Redis info
            info = await r.info('memory')
            
            return {
                'status': 'healthy',
                'latency_ms': round(latency_ms, 2),
                'used_memory': info.get('used_memory_human', 'unknown'),
                'connected_clients': info.get('connected_clients', 0),
            }
            
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            return {
                'status': 'unhealthy',
                'error': str(e)
            }


# Singleton instance
redis_stats = RedisStatsService()
