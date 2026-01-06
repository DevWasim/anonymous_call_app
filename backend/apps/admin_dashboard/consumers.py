"""
Admin WebSocket Consumer - Real-time stats streaming for admin dashboard.
Read-only, authenticated connection only.
"""

import asyncio
import json
import logging
from typing import Optional

from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async

from .services.redis_stats import redis_stats

logger = logging.getLogger(__name__)


class AdminDashboardConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for admin dashboard.
    Streams real-time stats to authenticated admins.
    
    Features:
    - Admin-only authentication
    - Read-only (no control commands)
    - Periodic stats updates
    - Graceful disconnect
    """
    
    UPDATE_INTERVAL = 3  # Seconds between stats updates
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.is_authenticated = False
        self.update_task: Optional[asyncio.Task] = None
        self.admin_user = None
    
    async def connect(self):
        """Handle admin WebSocket connection."""
        # Check authentication
        user = self.scope.get('user')
        
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return
        
        if not (user.is_staff or user.is_superuser):
            await self.close(code=4003)
            return
        
        self.is_authenticated = True
        self.admin_user = user
        
        await self.accept()
        
        # Join admin broadcast group
        await self.channel_layer.group_add(
            "admin_dashboard",
            self.channel_name
        )
        
        # Send initial stats
        await self.send_stats()
        
        # Start periodic updates
        self.update_task = asyncio.create_task(self.periodic_stats_update())
        
        logger.info(f"Admin WebSocket connected: {user.username}")
    
    async def disconnect(self, code):
        """Handle WebSocket disconnection."""
        # Cancel update task
        if self.update_task:
            self.update_task.cancel()
            try:
                await self.update_task
            except asyncio.CancelledError:
                pass
        
        # Leave admin group
        await self.channel_layer.group_discard(
            "admin_dashboard",
            self.channel_name
        )
        
        if self.admin_user:
            logger.info(f"Admin WebSocket disconnected: {self.admin_user.username}")
    
    async def receive(self, text_data):
        """
        Handle incoming messages.
        Admin WebSocket is read-only - no commands accepted.
        """
        try:
            data = json.loads(text_data)
            msg_type = data.get('type')
            
            # Only allow ping/pong and manual refresh
            if msg_type == 'ping':
                await self.send_json({'type': 'pong'})
            elif msg_type == 'refresh':
                await self.send_stats()
            else:
                await self.send_json({
                    'type': 'error',
                    'message': 'Read-only connection. No commands accepted.'
                })
        except json.JSONDecodeError:
            pass
    
    async def periodic_stats_update(self):
        """Periodically send stats to admin."""
        while True:
            try:
                await asyncio.sleep(self.UPDATE_INTERVAL)
                await self.send_stats()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Stats update error: {e}")
    
    async def send_stats(self):
        """Fetch and send current stats."""
        try:
            stats = await redis_stats.get_live_stats()
            
            await self.send_json({
                'type': 'stats_update',
                'data': stats
            })
        except Exception as e:
            logger.error(f"Failed to send stats: {e}")
    
    async def send_json(self, data: dict):
        """Send JSON message."""
        await self.send(text_data=json.dumps(data))
    
    # ─────────────────────────────────────────────────────────────
    # Channel Layer Event Handlers
    # ─────────────────────────────────────────────────────────────
    
    async def admin_notification(self, event):
        """Handle admin notification broadcast."""
        await self.send_json({
            'type': 'notification',
            'data': event.get('data', {})
        })
    
    async def stats_broadcast(self, event):
        """Handle stats broadcast."""
        await self.send_json({
            'type': 'stats_update',
            'data': event.get('data', {})
        })
    
    async def new_report(self, event):
        """Notify admin of new report."""
        await self.send_json({
            'type': 'new_report',
            'data': event.get('data', {})
        })
