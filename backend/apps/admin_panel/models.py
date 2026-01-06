"""
Admin panel database models.
MySQL-only models for persistent admin data.
"""

import uuid
from django.db import models
from django.contrib.auth.models import User


class Report(models.Model):
    """
    User report model.
    Stores reports submitted by users about inappropriate behavior.
    """
    
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('reviewed', 'Reviewed'),
        ('actioned', 'Action Taken'),
        ('dismissed', 'Dismissed'),
    ]
    
    REASON_CHOICES = [
        ('harassment', 'Harassment'),
        ('inappropriate_content', 'Inappropriate Content'),
        ('spam', 'Spam'),
        ('hate_speech', 'Hate Speech'),
        ('underage', 'Underage User'),
        ('illegal_activity', 'Illegal Activity'),
        ('other', 'Other'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reporter_session = models.CharField(
        max_length=64,
        help_text="Session ID of the reporter"
    )
    reported_session = models.CharField(
        max_length=64,
        help_text="Session ID of the reported user"
    )
    reason = models.CharField(max_length=50, choices=REASON_CHOICES)
    description = models.TextField(blank=True, help_text="Additional details")
    ip_address = models.GenericIPAddressField(help_text="Reporter's IP")
    reported_ip = models.GenericIPAddressField(
        null=True, 
        blank=True,
        help_text="Reported user's IP"
    )
    room_id = models.CharField(
        max_length=64, 
        blank=True,
        help_text="Room where incident occurred"
    )
    mode = models.CharField(
        max_length=10,
        blank=True,
        help_text="Chat mode (video, audio, text)"
    )
    reported_country = models.CharField(
        max_length=2,
        blank=True,
        help_text="Country code of reported user"
    )
    reported_vpn_detected = models.BooleanField(
        default=False,
        help_text="Whether reported user was using VPN/proxy"
    )
    reporter_country = models.CharField(
        max_length=2,
        blank=True,
        help_text="Country code of reporter"
    )
    status = models.CharField(
        max_length=20, 
        choices=STATUS_CHOICES, 
        default='pending'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='reviewed_reports'
    )
    review_notes = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['status', 'resolved_at']),
            models.Index(fields=['reported_session']),
            models.Index(fields=['reported_ip']),
        ]
    
    def __str__(self):
        return f"Report {self.id} - {self.reason} ({self.status})"


class Ban(models.Model):
    """
    Ban model for blocking users.
    Supports IP-based and fingerprint-based bans.
    """
    
    TYPE_CHOICES = [
        ('ip', 'IP Address'),
        ('fingerprint', 'Browser Fingerprint'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    identifier = models.CharField(
        max_length=128,
        help_text="IP address or fingerprint hash"
    )
    identifier_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    reason = models.TextField(help_text="Reason for ban")
    related_report = models.ForeignKey(
        Report,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resulting_bans'
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='issued_bans'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(
        null=True, 
        blank=True,
        help_text="Null for permanent bans"
    )
    is_active = models.BooleanField(default=True)
    lifted_at = models.DateTimeField(null=True, blank=True)
    lifted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lifted_bans'
    )
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['identifier', 'identifier_type', 'is_active']),
            models.Index(fields=['expires_at']),
            models.Index(fields=['created_at']),
        ]
        # Removed unique_together to allow ban history tracking
    
    @property
    def is_permanent(self):
        """Check if this is a permanent ban (no expiry date)."""
        return self.expires_at is None and self.is_active
    
    def __str__(self):
        status = "Active" if self.is_active else "Inactive"
        ban_type = "Permanent" if self.is_permanent else "Temporary"
        return f"{ban_type} Ban ({status}): {self.identifier_type} {self.identifier[:20]}..."
    
    def __repr__(self):
        return f"<Ban id={self.id} identifier={self.identifier} active={self.is_active}>"


class SessionLog(models.Model):
    """
    Session analytics log.
    Stores anonymized session data for analytics.
    """
    
    MODE_CHOICES = [
        ('video', 'Video Chat'),
        ('audio', 'Audio Chat'),
        ('text', 'Text Chat'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session_id = models.CharField(max_length=64)
    mode = models.CharField(max_length=10, choices=MODE_CHOICES)
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.IntegerField(null=True, blank=True)
    ip_address = models.GenericIPAddressField()
    country_code = models.CharField(max_length=2, blank=True)
    vpn_detected = models.BooleanField(
        default=False,
        help_text="Whether VPN/proxy was detected"
    )
    device_fingerprint = models.CharField(
        max_length=128,
        blank=True,
        help_text="Browser fingerprint hash"
    )
    user_agent = models.TextField(
        blank=True,
        help_text="User agent string"
    )
    was_matched = models.BooleanField(default=False)
    partner_found_at = models.DateTimeField(null=True, blank=True)
    ended_by = models.CharField(
        max_length=20,
        blank=True,
        help_text="skip, disconnect, partner_left, ban, etc."
    )
    
    class Meta:
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['started_at']),
            models.Index(fields=['mode', 'started_at']),
        ]
    
    def __str__(self):
        return f"Session {self.session_id[:8]} - {self.mode}"


class AdminAuditLog(models.Model):
    """
    Audit log for admin actions.
    Tracks all admin activities for accountability.
    """
    
    ACTION_CHOICES = [
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('ban_user', 'Ban User'),
        ('unban_user', 'Unban User'),
        ('lift_ban', 'Lift Ban'),
        ('review_report', 'Review Report'),
        ('dismiss_report', 'Dismiss Report'),
        ('ban_from_report', 'Ban From Report'),
        ('force_disconnect', 'Force Disconnect'),
        ('kill_room', 'Kill Room'),
        ('remove_from_queue', 'Remove From Queue'),
        ('view_stats', 'View Statistics'),
        ('export_data', 'Export Data'),
        ('watch_session', 'Watch Session'),
        ('view_chat_messages', 'View Chat Messages'),
        ('view_session_context', 'View Session Context'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    admin = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='audit_logs'
    )
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    target_type = models.CharField(
        max_length=50,
        blank=True,
        help_text="Type of target (report, ban, session, etc.)"
    )
    target_id = models.CharField(
        max_length=64,
        blank=True,
        help_text="ID of the target object"
    )
    details = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional action details"
    )
    ip_address = models.GenericIPAddressField()
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['admin', 'timestamp']),
            models.Index(fields=['action', 'timestamp']),
        ]
    
    def __str__(self):
        return f"{self.admin} - {self.action} at {self.timestamp}"


class AdminObservation(models.Model):
    """
    Admin observation/watch session tracker.
    Records when admins observe live sessions for audit purposes.
    """
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    admin = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='observations'
    )
    session_id = models.CharField(
        max_length=64,
        help_text="Session being observed"
    )
    room_id = models.CharField(
        max_length=64,
        blank=True,
        help_text="Room being observed (if applicable)"
    )
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When observation ended"
    )
    reason = models.TextField(
        help_text="Reason for observation (e.g., reviewing report #123)"
    )
    related_report = models.ForeignKey(
        Report,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='observations'
    )
    
    class Meta:
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['admin', 'started_at']),
            models.Index(fields=['session_id']),
            models.Index(fields=['room_id']),
        ]
    
    @property
    def duration_seconds(self):
        """Calculate observation duration in seconds."""
        if self.ended_at:
            delta = self.ended_at - self.started_at
            return int(delta.total_seconds())
        return None
    
    def __str__(self):
        status = "Active" if not self.ended_at else "Ended"
        return f"Observation by {self.admin.username} - {status}"


class DailyStats(models.Model):
    """
    Aggregated daily statistics.
    Pre-computed for dashboard performance.
    """
    
    date = models.DateField(unique=True, primary_key=True)
    total_sessions = models.IntegerField(default=0)
    video_sessions = models.IntegerField(default=0)
    audio_sessions = models.IntegerField(default=0)
    text_sessions = models.IntegerField(default=0)
    unique_users = models.IntegerField(default=0)
    total_matches = models.IntegerField(default=0)
    average_session_duration = models.FloatField(default=0)
    peak_concurrent_users = models.IntegerField(default=0)
    reports_received = models.IntegerField(default=0)
    bans_issued = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['-date']
        verbose_name_plural = 'Daily stats'
    
    def __str__(self):
        return f"Stats for {self.date}"
