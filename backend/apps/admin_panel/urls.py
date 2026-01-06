"""
Admin panel URL configuration.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from . import moderation_views

router = DefaultRouter()
router.register(r'reports', views.ReportViewSet, basename='report')
router.register(r'bans', views.BanViewSet, basename='ban')
router.register(r'sessions', views.SessionLogViewSet, basename='session')
router.register(r'audit-logs', views.AdminAuditLogViewSet, basename='audit-log')
router.register(r'daily-stats', views.DailyStatsViewSet, basename='daily-stats')

urlpatterns = [
    # Authentication
    path('auth/login/', views.AdminLoginView.as_view(), name='admin-login'),
    path('auth/logout/', views.AdminLogoutView.as_view(), name='admin-logout'),
    path('auth/me/', views.AdminMeView.as_view(), name='admin-me'),
    
    # Live stats and monitoring
    path('live-stats/', views.LiveStatsView.as_view(), name='live-stats'),
    path('active-sessions/', views.ActiveSessionsView.as_view(), name='active-sessions'),
    path('active-rooms/', views.ActiveRoomsView.as_view(), name='active-rooms'),
    
    # Admin Actions
    path('force-disconnect/', views.ForceDisconnectView.as_view(), name='force-disconnect'),
    path('kill-room/', views.KillRoomView.as_view(), name='kill-room'),
    path('remove-from-queue/', views.RemoveFromQueueView.as_view(), name='remove-from-queue'),
    
    # Moderation features
    path('sessions/<str:session_id>/context/', moderation_views.SessionContextView.as_view(), name='session-context'),
    path('sessions/<str:session_id>/messages/', moderation_views.SessionMessagesView.as_view(), name='session-messages'),
    path('sessions/observe/', moderation_views.ObserveSessionView.as_view(), name='observe-session'),
    
    # ViewSet routes
    path('', include(router.urls)),
]

# Public report endpoint (separate from admin)
public_urlpatterns = [
    path('report/', views.PublicReportView.as_view(), name='public-report'),
]
