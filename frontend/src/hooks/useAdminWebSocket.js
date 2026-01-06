/**
 * useAdminWebSocket Hook
 * Real-time stats via admin WebSocket
 * Read-only, auto-reconnect, graceful cleanup
 */

import { useState, useEffect, useRef, useCallback } from 'react';

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws';

export function useAdminWebSocket() {
    const [stats, setStats] = useState({
        online_users: 0,
        active_rooms: 0,
        in_queue: 0,
        pending_reports: 0,
        queue_video: 0,
        queue_audio: 0,
        queue_text: 0,
    });

    const [isConnected, setIsConnected] = useState(false);
    const [error, setError] = useState(null);

    const wsRef = useRef(null);
    const reconnectTimeoutRef = useRef(null);
    const reconnectAttempts = useRef(0);
    const maxReconnectAttempts = 5;

    const connect = useCallback(() => {
        if (wsRef.current?.readyState === WebSocket.OPEN) return;

        try {
            const ws = new WebSocket(`${WS_URL}/admin/dashboard/`);
            wsRef.current = ws;

            ws.onopen = () => {
                setIsConnected(true);
                setError(null);
                reconnectAttempts.current = 0;
            };

            ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);

                    if (data.type === 'stats_update' || data.stats) {
                        const newStats = data.stats || data;
                        setStats(prev => ({
                            ...prev,
                            online_users: newStats.online_users ?? newStats.total_online ?? prev.online_users,
                            active_rooms: newStats.active_rooms ?? newStats.rooms ?? prev.active_rooms,
                            in_queue: newStats.in_queue ?? newStats.queue_total ?? prev.in_queue,
                            pending_reports: newStats.pending_reports ?? prev.pending_reports,
                            queue_video: newStats.queue_video ?? newStats.queues?.video ?? prev.queue_video,
                            queue_audio: newStats.queue_audio ?? newStats.queues?.audio ?? prev.queue_audio,
                            queue_text: newStats.queue_text ?? newStats.queues?.text ?? prev.queue_text,
                        }));
                    }
                } catch (e) {
                    console.error('Failed to parse WebSocket message:', e);
                }
            };

            ws.onerror = () => {
                setError('Connection error');
            };

            ws.onclose = () => {
                setIsConnected(false);
                wsRef.current = null;

                // Auto-reconnect with backoff
                if (reconnectAttempts.current < maxReconnectAttempts) {
                    const delay = Math.min(1000 * Math.pow(2, reconnectAttempts.current), 10000);
                    reconnectAttempts.current += 1;
                    reconnectTimeoutRef.current = setTimeout(connect, delay);
                } else {
                    setError('Connection lost. Please refresh the page.');
                }
            };
        } catch (e) {
            setError('Failed to connect');
        }
    }, []);

    const disconnect = useCallback(() => {
        if (reconnectTimeoutRef.current) {
            clearTimeout(reconnectTimeoutRef.current);
        }
        if (wsRef.current) {
            wsRef.current.close();
            wsRef.current = null;
        }
        setIsConnected(false);
    }, []);

    useEffect(() => {
        connect();
        return () => disconnect();
    }, [connect, disconnect]);

    return { stats, isConnected, error };
}

export default useAdminWebSocket;
