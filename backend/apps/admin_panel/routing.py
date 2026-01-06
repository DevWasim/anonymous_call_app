"""
Admin panel WebSocket URL routing.
"""

from django.urls import re_path, path
from . import consumers
from .admin_observer_consumer import AdminObserverConsumer

websocket_urlpatterns = [
    re_path(r'ws/admin/stats/$', consumers.AdminStatsConsumer.as_asgi()),
    re_path(r'ws/admin/notifications/$', consumers.AdminNotificationConsumer.as_asgi()),
    path('ws/admin/observe/<str:room_id>/', AdminObserverConsumer.as_asgi()),
]
