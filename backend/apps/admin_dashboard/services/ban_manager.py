"""
Ban Manager Service - Handles ban creation, enforcement, and revocation.
Uses Redis for real-time enforcement and MySQL for persistence.
"""

import asyncio
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

import redis.asyncio as redis
from django.conf import settings
from django.utils import timezone
from asgiref.sync import sync_to_async

from ..models import Ban, AuditLog

logger = logging.getLogger(__name__)


class BanManager:
    """
    Manages bans with Redis enforcement and MySQL persistence.
    """
    
    BAN_IP_PREFIX = "ban:ip:"
    BAN_FP_PREFIX = "ban:fp:"
    BAN_SESSION_PREFIX = "ban:session:"
    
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
    # Ban Creation
    # ─────────────────────────────────────────────────────────────
    
    async def create_ban(
        self,
        ban_type: str,
        ban_value: str,
        reason: str,
        admin_user,
        is_permanent: bool = False,
        duration_hours: int = 24,
        source_report_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Create a new ban - saves to MySQL and enforces in Redis.
        """
        try:
            # Calculate expiry
            expires_at = None
            if not is_permanent:
                expires_at = timezone.now() + timedelta(hours=duration_hours)
            
            # Create in database
            ban = await sync_to_async(Ban.objects.create)(
                ban_type=ban_type,
                ban_value=ban_value,
                reason=reason,
                is_permanent=is_permanent,
                expires_at=expires_at,
                created_by=admin_user,
                source_report_id=source_report_id,
            )
            
            # Enforce in Redis
            await self._enforce_ban_in_redis(ban)
            
            logger.info(f"Ban created: {ban.id} by {admin_user.username}")
            
            return {
                'success': True,
                'ban_id': ban.id,
                'expires_at': expires_at.isoformat() if expires_at else None,
            }
            
        except Exception as e:
            logger.error(f"Failed to create ban: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _enforce_ban_in_redis(self, ban: Ban) -> None:
        """Add ban to Redis for real-time enforcement."""
        r = await self.get_redis()
        
        # Determine key prefix
        if ban.ban_type == Ban.BanType.IP_HASH:
            key = f"{self.BAN_IP_PREFIX}{ban.ban_value}"
        elif ban.ban_type == Ban.BanType.FINGERPRINT:
            key = f"{self.BAN_FP_PREFIX}{ban.ban_value}"
        else:
            key = f"{self.BAN_SESSION_PREFIX}{ban.ban_value}"
        
        # Set ban in Redis
        if ban.is_permanent:
            await r.set(key, str(ban.id))
        else:
            # Calculate TTL
            ttl = int((ban.expires_at - timezone.now()).total_seconds())
            if ttl > 0:
                await r.setex(key, ttl, str(ban.id))
    
    # ─────────────────────────────────────────────────────────────
    # Ban Checking
    # ─────────────────────────────────────────────────────────────
    
    async def is_banned(self, ip_hash: str = None, fingerprint: str = None, session_id: str = None) -> Dict[str, Any]:
        """
        Check if any of the identifiers are banned.
        Returns ban details if found.
        """
        try:
            r = await self.get_redis()
            
            checks = []
            if ip_hash:
                checks.append((f"{self.BAN_IP_PREFIX}{ip_hash}", 'ip_hash'))
            if fingerprint:
                checks.append((f"{self.BAN_FP_PREFIX}{fingerprint}", 'fingerprint'))
            if session_id:
                checks.append((f"{self.BAN_SESSION_PREFIX}{session_id}", 'session'))
            
            for key, ban_type in checks:
                ban_id = await r.get(key)
                if ban_id:
                    return {
                        'is_banned': True,
                        'ban_type': ban_type,
                        'ban_id': int(ban_id),
                    }
            
            return {'is_banned': False}
            
        except Exception as e:
            logger.error(f"Ban check failed: {e}")
            return {'is_banned': False, 'error': str(e)}
    
    # ─────────────────────────────────────────────────────────────
    # Ban Revocation
    # ─────────────────────────────────────────────────────────────
    
    async def revoke_ban(
        self,
        ban_id: int,
        admin_user,
        revoke_reason: str = "",
    ) -> Dict[str, Any]:
        """Revoke an existing ban."""
        try:
            # Get ban from database
            ban = await sync_to_async(Ban.objects.get)(id=ban_id, is_revoked=False)
            
            # Mark as revoked
            ban.is_revoked = True
            ban.revoked_at = timezone.now()
            ban.revoked_by = admin_user
            ban.revoke_reason = revoke_reason
            await sync_to_async(ban.save)()
            
            # Remove from Redis
            await self._remove_ban_from_redis(ban)
            
            logger.info(f"Ban revoked: {ban_id} by {admin_user.username}")
            
            return {'success': True, 'ban_id': ban_id}
            
        except Ban.DoesNotExist:
            return {'success': False, 'error': 'Ban not found or already revoked'}
        except Exception as e:
            logger.error(f"Failed to revoke ban: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _remove_ban_from_redis(self, ban: Ban) -> None:
        """Remove ban from Redis."""
        r = await self.get_redis()
        
        if ban.ban_type == Ban.BanType.IP_HASH:
            key = f"{self.BAN_IP_PREFIX}{ban.ban_value}"
        elif ban.ban_type == Ban.BanType.FINGERPRINT:
            key = f"{self.BAN_FP_PREFIX}{ban.ban_value}"
        else:
            key = f"{self.BAN_SESSION_PREFIX}{ban.ban_value}"
        
        await r.delete(key)
    
    # ─────────────────────────────────────────────────────────────
    # Sync Bans
    # ─────────────────────────────────────────────────────────────
    
    async def sync_bans_to_redis(self) -> int:
        """
        Sync all active bans from MySQL to Redis.
        Useful on startup or after Redis restart.
        Returns count of synced bans.
        """
        try:
            active_bans = await sync_to_async(list)(
                Ban.objects.filter(
                    is_revoked=False
                ).filter(
                    models.Q(is_permanent=True) | 
                    models.Q(expires_at__gt=timezone.now())
                )
            )
            
            for ban in active_bans:
                await self._enforce_ban_in_redis(ban)
            
            logger.info(f"Synced {len(active_bans)} bans to Redis")
            return len(active_bans)
            
        except Exception as e:
            logger.error(f"Ban sync failed: {e}")
            return 0


# Singleton instance
ban_manager = BanManager()
