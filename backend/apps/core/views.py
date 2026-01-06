"""
Core API views.
"""

from django.http import JsonResponse
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """
    Health check endpoint for load balancers and monitoring.
    """
    return Response({
        'status': 'healthy',
        'service': 'anon-chat-backend'
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def webrtc_config(request):
    """
    Get WebRTC configuration for clients.
    Returns STUN/TURN server configuration.
    """
    config = settings.WEBRTC_CONFIG
    
    ice_servers = [
        {'urls': config['STUN_SERVER']}
    ]
    
    # Add TURN server if configured
    if config['TURN_SERVER']:
        ice_servers.append({
            'urls': config['TURN_SERVER'],
            'username': config['TURN_USERNAME'],
            'credential': config['TURN_PASSWORD']
        })
    
    return Response({
        'iceServers': ice_servers,
        'iceCandidatePoolSize': 10
    })


def custom_404(request, exception=None):
    """Custom 404 handler."""
    return JsonResponse({
        'error': 'Not found',
        'status': 404
    }, status=404)


def custom_500(request):
    """Custom 500 handler."""
    return JsonResponse({
        'error': 'Internal server error',
        'status': 500
    }, status=500)
