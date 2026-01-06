"""
Audit Logger Service - Immutable audit trail for all admin actions.
Every admin operation is logged with full context.
"""

import logging
from typing import Optional, Dict, Any

from django.contrib.auth import get_user_model
from asgiref.sync import sync_to_async

from ..models import AuditLog

logger = logging.getLogger(__name__)
User = get_user_model()


class AuditLogger:
    """
    Provides immutable audit logging for admin actions.
    All logs are write-only - no edits or deletes.
    """
    
    @staticmethod
    async def log(
        admin_user,
        action_type: str,
        target_type: str = "",
        target_id: str = "",
        metadata: Dict[str, Any] = None,
        ip_address: str = None,
        user_agent: str = "",
    ) -> Optional[int]:
        """
        Log an admin action.
        Returns the log ID on success.
        """
        try:
            log_entry = await sync_to_async(AuditLog.objects.create)(
                admin_user=admin_user,
                admin_username=admin_user.username if admin_user else "system",
                action_type=action_type,
                target_type=target_type,
                target_id=str(target_id),
                metadata=metadata or {},
                ip_address=ip_address,
                user_agent=user_agent[:500] if user_agent else "",
            )
            
            logger.info(f"Audit log created: {action_type} by {admin_user.username if admin_user else 'system'}")
            return log_entry.id
            
        except Exception as e:
            logger.error(f"Failed to create audit log: {e}")
            return None
    
    @staticmethod
    def log_sync(
        admin_user,
        action_type: str,
        target_type: str = "",
        target_id: str = "",
        metadata: Dict[str, Any] = None,
        ip_address: str = None,
        user_agent: str = "",
    ) -> Optional[int]:
        """
        Synchronous version of log for use in non-async contexts.
        """
        try:
            log_entry = AuditLog.objects.create(
                admin_user=admin_user,
                admin_username=admin_user.username if admin_user else "system",
                action_type=action_type,
                target_type=target_type,
                target_id=str(target_id),
                metadata=metadata or {},
                ip_address=ip_address,
                user_agent=user_agent[:500] if user_agent else "",
            )
            
            logger.info(f"Audit log created: {action_type} by {admin_user.username if admin_user else 'system'}")
            return log_entry.id
            
        except Exception as e:
            logger.error(f"Failed to create audit log: {e}")
            return None
    
    # ─────────────────────────────────────────────────────────────
    # Convenience Methods
    # ─────────────────────────────────────────────────────────────
    
    @classmethod
    async def log_login(cls, admin_user, ip_address: str, user_agent: str) -> Optional[int]:
        """Log admin login."""
        return await cls.log(
            admin_user=admin_user,
            action_type=AuditLog.ActionType.LOGIN,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    
    @classmethod
    async def log_logout(cls, admin_user, ip_address: str) -> Optional[int]:
        """Log admin logout."""
        return await cls.log(
            admin_user=admin_user,
            action_type=AuditLog.ActionType.LOGOUT,
            ip_address=ip_address,
        )
    
    @classmethod
    async def log_login_failed(cls, username: str, ip_address: str, user_agent: str) -> Optional[int]:
        """Log failed login attempt."""
        return await cls.log(
            admin_user=None,
            action_type=AuditLog.ActionType.LOGIN_FAILED,
            metadata={'attempted_username': username},
            ip_address=ip_address,
            user_agent=user_agent,
        )
    
    @classmethod
    async def log_ban_create(
        cls, 
        admin_user, 
        ban_id: int,
        ban_type: str,
        reason: str,
        ip_address: str
    ) -> Optional[int]:
        """Log ban creation."""
        return await cls.log(
            admin_user=admin_user,
            action_type=AuditLog.ActionType.BAN_CREATE,
            target_type='ban',
            target_id=str(ban_id),
            metadata={'ban_type': ban_type, 'reason': reason},
            ip_address=ip_address,
        )
    
    @classmethod
    async def log_ban_revoke(
        cls,
        admin_user,
        ban_id: int,
        reason: str,
        ip_address: str
    ) -> Optional[int]:
        """Log ban revocation."""
        return await cls.log(
            admin_user=admin_user,
            action_type=AuditLog.ActionType.BAN_REVOKE,
            target_type='ban',
            target_id=str(ban_id),
            metadata={'revoke_reason': reason},
            ip_address=ip_address,
        )
    
    @classmethod
    async def log_report_action(
        cls,
        admin_user,
        report_id: int,
        action_taken: str,
        ip_address: str
    ) -> Optional[int]:
        """Log report action."""
        return await cls.log(
            admin_user=admin_user,
            action_type=AuditLog.ActionType.REPORT_ACTION,
            target_type='report',
            target_id=str(report_id),
            metadata={'action_taken': action_taken},
            ip_address=ip_address,
        )
    
    @classmethod
    async def log_session_kick(
        cls,
        admin_user,
        session_hash: str,
        reason: str,
        ip_address: str
    ) -> Optional[int]:
        """Log session kick."""
        return await cls.log(
            admin_user=admin_user,
            action_type=AuditLog.ActionType.SESSION_KICK,
            target_type='session',
            target_id=session_hash[:16],
            metadata={'reason': reason},
            ip_address=ip_address,
        )
    
    @classmethod
    async def log_room_kill(
        cls,
        admin_user,
        room_id: str,
        reason: str,
        ip_address: str
    ) -> Optional[int]:
        """Log room termination."""
        return await cls.log(
            admin_user=admin_user,
            action_type=AuditLog.ActionType.ROOM_KILL,
            target_type='room',
            target_id=room_id[:20],
            metadata={'reason': reason},
            ip_address=ip_address,
        )


# Singleton instance
audit_logger = AuditLogger()
