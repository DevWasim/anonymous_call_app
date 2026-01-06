"""
Core URL configuration.
"""

from django.urls import path
from . import views

urlpatterns = [
    path('health/', views.health_check, name='health_check'),
    path('webrtc-config/', views.webrtc_config, name='webrtc_config'),
]
