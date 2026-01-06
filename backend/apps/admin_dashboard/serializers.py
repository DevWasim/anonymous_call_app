"""
Admin Dashboard Serializers - DRF serializers for API responses.
"""

from rest_framework import serializers
from .models import Report, Ban, AuditLog, AnalyticsSnapshot


class ReportSerializer(serializers.ModelSerializer):
    """Serializer for Report model."""
    
    reviewed_by_username = serializers.CharField(
        source='reviewed_by.username', 
        read_only=True,
        default=None
    )
    
    class Meta:
        model = Report
        fields = [
            'id', 'reporter_session_hash', 'reported_session_hash',
            'room_id', 'mode', 'reason', 'description',
            'status', 'admin_notes', 'action_taken',
            'created_at', 'reviewed_at', 'reviewed_by_username'
        ]
        read_only_fields = ['id', 'created_at']


class ReportActionSerializer(serializers.Serializer):
    """Serializer for taking action on a report."""
    
    action = serializers.ChoiceField(choices=[
        ('dismiss', 'Dismiss'),
        ('warning', 'Issue Warning'),
        ('temp_ban', 'Temporary Ban'),
        ('perm_ban', 'Permanent Ban'),
    ])
    admin_notes = serializers.CharField(max_length=1000, required=False, default='')
    ban_duration_hours = serializers.IntegerField(min_value=1, max_value=8760, required=False, default=24)


class BanSerializer(serializers.ModelSerializer):
    """Serializer for Ban model."""
    
    created_by_username = serializers.CharField(
        source='created_by.username',
        read_only=True,
        default=None
    )
    revoked_by_username = serializers.CharField(
        source='revoked_by.username',
        read_only=True,
        default=None
    )
    is_active = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = Ban
        fields = [
            'id', 'ban_type', 'ban_value', 'reason',
            'is_permanent', 'expires_at', 'is_active',
            'source_report', 'created_at', 'created_by_username',
            'is_revoked', 'revoked_at', 'revoked_by_username', 'revoke_reason'
        ]
        read_only_fields = ['id', 'created_at', 'is_active']


class CreateBanSerializer(serializers.Serializer):
    """Serializer for creating a new ban."""
    
    ban_type = serializers.ChoiceField(choices=[
        ('ip_hash', 'IP Hash'),
        ('fingerprint', 'Fingerprint'),
        ('session', 'Session'),
    ])
    ban_value = serializers.CharField(max_length=128)
    reason = serializers.CharField(max_length=500)
    is_permanent = serializers.BooleanField(default=False)
    duration_hours = serializers.IntegerField(min_value=1, max_value=8760, required=False, default=24)
    source_report_id = serializers.IntegerField(required=False, allow_null=True)


class RevokeBanSerializer(serializers.Serializer):
    """Serializer for revoking a ban."""
    
    reason = serializers.CharField(max_length=500, required=False, default='')


class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for AuditLog model."""
    
    class Meta:
        model = AuditLog
        fields = [
            'id', 'admin_username', 'action_type',
            'target_type', 'target_id', 'metadata',
            'ip_address', 'timestamp'
        ]


class AnalyticsSnapshotSerializer(serializers.ModelSerializer):
    """Serializer for AnalyticsSnapshot model."""
    
    class Meta:
        model = AnalyticsSnapshot
        fields = '__all__'


class LiveStatsSerializer(serializers.Serializer):
    """Serializer for live stats response."""
    
    online_total = serializers.IntegerField()
    online_video = serializers.IntegerField()
    online_audio = serializers.IntegerField()
    online_text = serializers.IntegerField()
    rooms_active = serializers.IntegerField()
    queue_video = serializers.IntegerField()
    queue_audio = serializers.IntegerField()
    queue_text = serializers.IntegerField()
    matches_today = serializers.IntegerField()
    skips_today = serializers.IntegerField()
    errors_today = serializers.IntegerField()
    timestamp = serializers.CharField()


class SessionSerializer(serializers.Serializer):
    """Serializer for active session data."""
    
    session_hash = serializers.CharField()
    mode = serializers.CharField()
    room_id = serializers.CharField(allow_blank=True)
    connected_at = serializers.CharField()
    ip_hash = serializers.CharField(allow_blank=True)


class RoomSerializer(serializers.Serializer):
    """Serializer for active room data."""
    
    room_id = serializers.CharField()
    mode = serializers.CharField()
    users_count = serializers.IntegerField()
    created_at = serializers.CharField()


class SystemHealthSerializer(serializers.Serializer):
    """Serializer for system health status."""
    
    redis = serializers.DictField()
    database = serializers.DictField()
    channels = serializers.DictField()
