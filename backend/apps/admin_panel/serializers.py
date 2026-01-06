"""
Admin panel serializers for REST API.
"""

from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Report, Ban, SessionLog, AdminAuditLog, DailyStats


class ReportSerializer(serializers.ModelSerializer):
    """Serializer for Report model."""
    
    reviewed_by_username = serializers.SerializerMethodField()
    
    class Meta:
        model = Report
        fields = [
            'id', 'reporter_session', 'reported_session', 'reason',
            'description', 'ip_address', 'reported_ip', 'room_id',
            'mode', 'status', 'created_at', 'updated_at',
            'reviewed_by', 'reviewed_by_username', 'review_notes'
        ]
        read_only_fields = [
            'id', 'reporter_session', 'reported_session', 'ip_address',
            'reported_ip', 'room_id', 'mode', 'created_at', 'updated_at'
        ]
    
    def get_reviewed_by_username(self, obj):
        return obj.reviewed_by.username if obj.reviewed_by else None


class ReportCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating reports (public endpoint)."""
    
    class Meta:
        model = Report
        fields = [
            'reported_session', 'reason', 'description', 'room_id', 'mode'
        ]


class BanSerializer(serializers.ModelSerializer):
    """Serializer for Ban model."""
    
    created_by_username = serializers.SerializerMethodField()
    lifted_by_username = serializers.SerializerMethodField()
    
    class Meta:
        model = Ban
        fields = [
            'id', 'identifier', 'identifier_type', 'reason',
            'related_report', 'created_by', 'created_by_username',
            'created_at', 'expires_at', 'is_active',
            'lifted_at', 'lifted_by', 'lifted_by_username'
        ]
        read_only_fields = [
            'id', 'created_by', 'created_at', 'lifted_at', 'lifted_by'
        ]
    
    def get_created_by_username(self, obj):
        return obj.created_by.username if obj.created_by else None
    
    def get_lifted_by_username(self, obj):
        return obj.lifted_by.username if obj.lifted_by else None


class BanCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating bans."""
    
    class Meta:
        model = Ban
        fields = [
            'identifier', 'identifier_type', 'reason',
            'related_report', 'expires_at'
        ]


class SessionLogSerializer(serializers.ModelSerializer):
    """Serializer for SessionLog model."""
    
    class Meta:
        model = SessionLog
        fields = [
            'id', 'session_id', 'mode', 'started_at', 'ended_at',
            'duration_seconds', 'ip_address', 'country_code',
            'was_matched', 'partner_found_at', 'ended_by'
        ]
        read_only_fields = ['id']


class AdminAuditLogSerializer(serializers.ModelSerializer):
    """Serializer for AdminAuditLog model."""
    
    admin_username = serializers.SerializerMethodField()
    
    class Meta:
        model = AdminAuditLog
        fields = [
            'id', 'admin', 'admin_username', 'action',
            'target_type', 'target_id', 'details',
            'ip_address', 'timestamp'
        ]
        read_only_fields = ['id', 'admin', 'ip_address', 'timestamp']
    
    def get_admin_username(self, obj):
        return obj.admin.username if obj.admin else None


class DailyStatsSerializer(serializers.ModelSerializer):
    """Serializer for DailyStats model."""
    
    class Meta:
        model = DailyStats
        fields = '__all__'


class LiveStatsSerializer(serializers.Serializer):
    """Serializer for real-time statistics from Redis."""
    
    online_users = serializers.IntegerField()
    active_rooms = serializers.IntegerField()
    queue_sizes = serializers.DictField(child=serializers.IntegerField())
    timestamp = serializers.DateTimeField()


class AdminLoginSerializer(serializers.Serializer):
    """Serializer for admin login."""
    
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, write_only=True)


class ForceDisconnectSerializer(serializers.Serializer):
    """Serializer for force disconnect action."""
    
    session_id = serializers.CharField(max_length=64)
    reason = serializers.CharField(max_length=255, required=False)
