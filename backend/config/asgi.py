"""
ASGI config for Anonymous Real-Time Communication Platform.

This is the entry point for ASGI-compatible web servers.
It routes HTTP and WebSocket connections to appropriate handlers.
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.core.asgi import get_asgi_application

from apps.matchmaking.routing import websocket_urlpatterns as matchmaking_urls
from apps.signaling.routing import websocket_urlpatterns as signaling_urls
from apps.chat.routing import websocket_urlpatterns as chat_urls
from apps.admin_panel.routing import websocket_urlpatterns as admin_urls
from apps.videocall.routing import websocket_urlpatterns as videocall_urls
from apps.admin_dashboard.routing import websocket_urlpatterns as admin_dashboard_urls
from apps.core.middleware import WebSocketAuthMiddleware

# Combine all WebSocket URL patterns
websocket_urlpatterns = (
    matchmaking_urls + 
    signaling_urls + 
    chat_urls + 
    admin_urls +
    videocall_urls +
    admin_dashboard_urls
)

application = ProtocolTypeRouter({
    # HTTP requests handled by Django
    "http": get_asgi_application(),
    
    # WebSocket connections with authentication
    "websocket": AllowedHostsOriginValidator(
        WebSocketAuthMiddleware(
            URLRouter(websocket_urlpatterns)
        )
    ),
})
