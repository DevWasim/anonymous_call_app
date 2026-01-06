"""
Admin panel WebSocket consumer for live statistics.
Pushes real-time updates to admin dashboard.
"""

import json
import logging
import asyncio
from channels.generic.websocket import AsyncWebsocketConsumer
from apps.core.utils import StatsManager

logger = logging.getLogger(__name__)


class AdminStatsConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for admin live statistics.
    Pushes real-time updates to admin dashboard.
    Admin authentication required.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.stats_manager = StatsManager()
    
    async def connect(self):
        """Handle WebSocket connection."""
        # Verify admin authentication
        user = self.scope.get('user')
        is_admin = self.scope.get('is_admin', False)
        
        if not is_admin:
            logger.warning("Admin stats connection rejected: Not an admin")
            await self.close(code=4003)
            return
        
        try:
            await self.accept()
            
            # Join admin stats group
            await self.channel_layer.group_add(
                "admin_stats",
                self.channel_name
            )
            
            # Send initial stats push
            await self._send_stats()
            
            logger.info(f"Admin stats connection accepted for user {user}")
        except Exception as e:
            logger.error(f"Failed to establish admin stats connection: {e}")
            await self.close(code=1011)
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection."""
        try:
            await self.channel_layer.group_discard(
                "admin_stats",
                self.channel_name
            )
            logger.info(f"Admin stats connection closed with code {close_code}")
        except Exception as e:
            logger.error(f"Error during admin stats disconnect: {e}")
    
    async def receive(self, text_data):
        """Handle incoming messages."""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'ping':
                await self.send_json({'type': 'pong'})
            elif message_type == 'get_stats':
                await self._send_stats()
            else:
                logger.warning(f"Unknown message type: {message_type}")
                
        except json.JSONDecodeError as e:
            logger.warning(f"Invalid JSON received: {e}")
        except Exception as e:
            logger.error(f"Admin stats receive error: {e}")
    
    async def _send_stats(self):
        """Fetch and send current stats."""
        try:
            stats = await self.stats_manager.get_all_stats()
            
            await self.send_json({
                'type': 'stats_update',
                'data': stats
            })
        except Exception as e:
            logger.error(f"Failed to send stats: {e}")
            # Send error notification to admin
            try:
                await self.send_json({
                    'type': 'error',
                    'message': 'Failed to fetch statistics. Please refresh.'
                })
            except:
                pass
    
    async def broadcast_stats(self, event):
        """Handle broadcast stats event from channel layer."""
        await self.send_json({
            'type': 'stats_update',
            'data': event['data']
        })
    
    async def send_json(self, data):
        """Helper to send JSON data."""
        await self.send(text_data=json.dumps(data))


class AdminNotificationConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for admin notifications.
    Receives alerts for new reports, suspicious activity, etc.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
    
    async def connect(self):
        """Handle WebSocket connection."""
        # Verify admin authentication
        is_admin = self.scope.get('is_admin', False)
        
        if not is_admin:
            await self.close(code=4003)
            return
        
        await self.accept()
        
        # Join admin notifications group
        await self.channel_layer.group_add(
            "admin_notifications",
            self.channel_name
        )
        
        logger.info("Admin notifications connection accepted")
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection."""
        await self.channel_layer.group_discard(
            "admin_notifications",
            self.channel_name
        )
    
    async def receive(self, text_data):
        """Handle incoming messages."""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'ping':
                await self.send_json({'type': 'pong'})
                
        except json.JSONDecodeError:
            pass
    
    async def new_report(self, event):
        """Handle new report notification."""
        await self.send_json({
            'type': 'new_report',
            'report': event['report']
        })
    
    async def high_traffic_alert(self, event):
        """Handle high traffic alert."""
        await self.send_json({
            'type': 'high_traffic_alert',
            'message': event['message'],
            'current_users': event['current_users']
        })
    
    async def suspicious_activity(self, event):
        """Handle suspicious activity alert."""
        await self.send_json({
            'type': 'suspicious_activity',
            'details': event['details']
        })
    
    async def send_json(self, data):
        """Helper to send JSON data."""
        await self.send(text_data=json.dumps(data))
