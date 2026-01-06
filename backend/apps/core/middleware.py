"""
Core middleware for security and WebSocket authentication.
"""

import uuid
import logging
from urllib.parse import parse_qs
from channels.middleware import BaseMiddleware
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware:
    """
    Middleware to add security headers to all HTTP responses.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        response = self.get_response(request)
        
        # Content Security Policy
        response['Content-Security-Policy'] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "media-src 'self' blob:; "
            "connect-src 'self' wss: ws:; "
            "frame-ancestors 'none';"
        )
        
        # Additional security headers
        response['X-Content-Type-Options'] = 'nosniff'
        response['X-Frame-Options'] = 'DENY'
        response['X-XSS-Protection'] = '1; mode=block'
        response['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response['Permissions-Policy'] = 'camera=*, microphone=*, geolocation=()'
        
        return response


class WebSocketAuthMiddleware(BaseMiddleware):
    """
    Custom middleware for WebSocket connections.
    Assigns anonymous session IDs to users and validates admin connections.
    """
    
    async def __call__(self, scope, receive, send):
        # Parse query string for session info
        query_string = scope.get('query_string', b'').decode()
        query_params = parse_qs(query_string)
        
        # Check if this is an admin connection
        admin_token = query_params.get('admin_token', [None])[0]
        
        if admin_token:
            # Validate admin session
            user = await self._get_admin_user(admin_token)
            scope['user'] = user
            scope['is_admin'] = user.is_authenticated and user.is_staff
        else:
            # Anonymous user - assign session ID
            scope['user'] = AnonymousUser()
            scope['is_admin'] = False
        
        # Generate or retrieve session ID
        session_id = query_params.get('session_id', [None])[0]
        if not session_id:
            session_id = str(uuid.uuid4())
        
        scope['session_id'] = session_id
        
        # Extract client IP
        scope['client_ip'] = self._get_client_ip(scope)
        
        return await super().__call__(scope, receive, send)
    
    @database_sync_to_async
    def _get_admin_user(self, token):
        """
        Validate admin token and return user.
        This uses session-based authentication.
        """
        from django.contrib.sessions.models import Session
        from django.contrib.auth import get_user_model
        
        User = get_user_model()
        
        try:
            session = Session.objects.get(session_key=token)
            user_id = session.get_decoded().get('_auth_user_id')
            if user_id:
                user = User.objects.get(pk=user_id)
                if user.is_staff:
                    return user
        except (Session.DoesNotExist, User.DoesNotExist):
            pass
        
        return AnonymousUser()
    
    def _get_client_ip(self, scope):
        """
        Extract client IP from WebSocket scope.
        Handles proxied connections.
        """
        headers = dict(scope.get('headers', []))
        
        # Check for forwarded headers (reverse proxy)
        x_forwarded_for = headers.get(b'x-forwarded-for', b'').decode()
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        
        x_real_ip = headers.get(b'x-real-ip', b'').decode()
        if x_real_ip:
            return x_real_ip
        
        # Direct connection
        client = scope.get('client')
        if client:
            return client[0]
        
        return '0.0.0.0'


class RateLimitMiddleware(BaseMiddleware):
    """
    Rate limiting middleware for WebSocket connections.
    Uses Redis to track connection attempts.
    """
    
    async def __call__(self, scope, receive, send):
        from apps.core.utils import RateLimiter
        
        client_ip = scope.get('client_ip', '0.0.0.0')
        
        # Check rate limit
        rate_limiter = RateLimiter()
        is_allowed = await rate_limiter.check_connection_rate(client_ip)
        
        if not is_allowed:
            logger.warning(f"Rate limit exceeded for IP: {client_ip}")
            # Close connection immediately
            await send({
                'type': 'websocket.close',
                'code': 4029  # Custom code for rate limit
            })
            return
        
        return await super().__call__(scope, receive, send)
