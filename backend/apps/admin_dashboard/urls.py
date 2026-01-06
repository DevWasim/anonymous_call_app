"""
Admin Dashboard URL routing - Secure API endpoints.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    LiveStatsView, ActiveSessionsView, ActiveRoomsView,
    ReportViewSet, BanViewSet, AuditLogViewSet,
    SessionControlView, AnalyticsView, SystemHealthView
)

# Router for ViewSets
router = DefaultRouter()
router.register(r'reports', ReportViewSet, basename='admin-reports')
router.register(r'bans', BanViewSet, basename='admin-bans')
router.register(r'audit-logs', AuditLogViewSet, basename='admin-audit')

urlpatterns = [
    # ViewSet routes
    path('', include(router.urls)),
    
    # Live stats
    path('stats/live/', LiveStatsView.as_view(), name='admin-live-stats'),
    path('sessions/', ActiveSessionsView.as_view(), name='admin-sessions'),
    path('rooms/', ActiveRoomsView.as_view(), name='admin-rooms'),
    
    # Session control
    path('control/<str:action_type>/', SessionControlView.as_view(), name='admin-control'),
    
    # Analytics
    path('analytics/', AnalyticsView.as_view(), name='admin-analytics'),
    
    # System health
    path('system/health/', SystemHealthView.as_view(), name='admin-health'),
]
