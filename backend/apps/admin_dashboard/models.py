"""
Admin Dashboard Models - MySQL persistence for reports, bans, audit logs, and analytics.
All models store only metadata and hashed identifiers - never sensitive content.
"""

from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()


class Report(models.Model):
    """
    User reports for moderation.
    Stores hashed identifiers only - no actual content.
    """
    
    class ReasonChoice(models.TextChoices):
        HARASSMENT = 'harassment', 'Harassment'
        SPAM = 'spam', 'Spam'
        INAPPROPRIATE = 'inappropriate', 'Inappropriate Content'
        UNDERAGE = 'underage', 'Underage User'
        THREATS = 'threats', 'Threats/Violence'
        OTHER = 'other', 'Other'
    
    class StatusChoice(models.TextChoices):
        PENDING = 'pending', 'Pending Review'
        REVIEWED = 'reviewed', 'Under Review'
        ACTIONED = 'actioned', 'Action Taken'
        DISMISSED = 'dismissed', 'Dismissed'
    
    class ActionChoice(models.TextChoices):
        NONE = 'none', 'No Action'
        WARNING = 'warning', 'Warning Issued'
        TEMP_BAN = 'temp_ban', 'Temporary Ban'
        PERM_BAN = 'perm_ban', 'Permanent Ban'
    
    # Reporter info (hashed)
    reporter_session_hash = models.CharField(max_length=64, db_index=True)
    reporter_ip_hash = models.CharField(max_length=64, blank=True)
    
    # Reported user info (hashed)
    reported_session_hash = models.CharField(max_length=64, db_index=True)
    reported_ip_hash = models.CharField(max_length=64, blank=True)
    
    # Context
    room_id = models.CharField(max_length=64, blank=True)
    mode = models.CharField(max_length=20, blank=True)  # video, audio, text
    
    # Report details
    reason = models.CharField(max_length=20, choices=ReasonChoice.choices)
    description = models.TextField(max_length=500, blank=True)
    
    # Status & resolution
    status = models.CharField(
        max_length=20, 
        choices=StatusChoice.choices, 
        default=StatusChoice.PENDING,
        db_index=True
    )
    admin_notes = models.TextField(blank=True)
    action_taken = models.CharField(
        max_length=20, 
        choices=ActionChoice.choices, 
        default=ActionChoice.NONE
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='dashboard_reviewed_reports'
    )
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['reported_session_hash']),
        ]
    
    def __str__(self):
        return f"Report #{self.id} - {self.reason} ({self.status})"


class Ban(models.Model):
    """
    Ban records with Redis enforcement.
    Supports temporary and permanent bans by IP or fingerprint.
    """
    
    class BanType(models.TextChoices):
        IP_HASH = 'ip_hash', 'IP Address (Hashed)'
        FINGERPRINT = 'fingerprint', 'Browser Fingerprint'
        SESSION = 'session', 'Session ID'
    
    ban_type = models.CharField(max_length=20, choices=BanType.choices)
    ban_value = models.CharField(max_length=128, db_index=True)
    
    reason = models.TextField()
    is_permanent = models.BooleanField(default=False)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    
    # Source
    source_report = models.ForeignKey(
        Report, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='resulting_bans'
    )
    
    # Creation
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True,
        related_name='dashboard_created_bans'
    )
    
    # Revocation
    is_revoked = models.BooleanField(default=False)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='dashboard_revoked_bans'
    )
    revoke_reason = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['ban_type', 'ban_value']),
            models.Index(fields=['is_revoked', 'expires_at']),
        ]
    
    def __str__(self):
        status = "revoked" if self.is_revoked else ("permanent" if self.is_permanent else "temporary")
        return f"Ban #{self.id} - {self.ban_type} ({status})"
    
    @property
    def is_active(self):
        """Check if ban is currently active."""
        if self.is_revoked:
            return False
        if self.is_permanent:
            return True
        if self.expires_at:
            return timezone.now() < self.expires_at
        return True


class AuditLog(models.Model):
    """
    Immutable audit trail for all admin actions.
    Every admin operation is logged here.
    """
    
    class ActionType(models.TextChoices):
        # Auth
        LOGIN = 'login', 'Admin Login'
        LOGOUT = 'logout', 'Admin Logout'
        LOGIN_FAILED = 'login_failed', 'Failed Login Attempt'
        
        # Reports
        REPORT_VIEW = 'report_view', 'Viewed Report'
        REPORT_ACTION = 'report_action', 'Actioned Report'
        REPORT_DISMISS = 'report_dismiss', 'Dismissed Report'
        
        # Bans
        BAN_CREATE = 'ban_create', 'Created Ban'
        BAN_REVOKE = 'ban_revoke', 'Revoked Ban'
        
        # Session control
        SESSION_KICK = 'session_kick', 'Kicked Session'
        ROOM_KILL = 'room_kill', 'Killed Room'
        QUEUE_EVICT = 'queue_evict', 'Evicted from Queue'
        
        # Other
        SETTINGS_CHANGE = 'settings_change', 'Changed Settings'
        EXPORT_DATA = 'export_data', 'Exported Data'
    
    admin_user = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True,
        related_name='dashboard_audit_logs'
    )
    admin_username = models.CharField(max_length=150)  # Stored separately for history
    
    action_type = models.CharField(max_length=30, choices=ActionType.choices, db_index=True)
    
    # Target entity
    target_type = models.CharField(max_length=30, blank=True)  # report, ban, session, room
    target_id = models.CharField(max_length=100, blank=True)
    
    # Metadata (non-sensitive)
    metadata = models.JSONField(default=dict, blank=True)
    
    # Request info
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)
    
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    
    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['admin_user', 'timestamp']),
            models.Index(fields=['action_type', 'timestamp']),
        ]
    
    def __str__(self):
        return f"{self.admin_username} - {self.action_type} @ {self.timestamp}"
    
    def save(self, *args, **kwargs):
        # Store username for historical reference
        if self.admin_user and not self.admin_username:
            self.admin_username = self.admin_user.username
        super().save(*args, **kwargs)


class AnalyticsSnapshot(models.Model):
    """
    Daily aggregated analytics.
    Privacy-safe, no personal data stored.
    """
    
    snapshot_date = models.DateField(unique=True, db_index=True)
    
    # User counts
    total_sessions = models.IntegerField(default=0)
    unique_users = models.IntegerField(default=0)  # Based on hashed fingerprints
    peak_concurrent = models.IntegerField(default=0)
    
    # Mode breakdown
    video_sessions = models.IntegerField(default=0)
    audio_sessions = models.IntegerField(default=0)
    text_sessions = models.IntegerField(default=0)
    
    # Matching
    total_matches = models.IntegerField(default=0)
    total_skips = models.IntegerField(default=0)
    match_success_rate = models.FloatField(default=0.0)  # Percentage
    
    # Session quality
    avg_session_duration = models.IntegerField(default=0)  # Seconds
    avg_match_wait_time = models.IntegerField(default=0)  # Seconds
    
    # Issues
    total_errors = models.IntegerField(default=0)
    webrtc_failures = models.IntegerField(default=0)
    
    # Moderation
    reports_received = models.IntegerField(default=0)
    reports_actioned = models.IntegerField(default=0)
    bans_issued = models.IntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-snapshot_date']
        verbose_name_plural = 'Analytics Snapshots'
    
    def __str__(self):
        return f"Analytics - {self.snapshot_date}"
