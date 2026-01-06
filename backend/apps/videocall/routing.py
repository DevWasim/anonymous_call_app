"""URL routing for video call WebSocket."""

from django.urls import re_path
from .consumers import VideoCallConsumer

websocket_urlpatterns = [
    re_path(r'^ws/videocall/$', VideoCallConsumer.as_asgi()),
]
