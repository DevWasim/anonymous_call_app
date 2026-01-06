/**
 * Custom hook for WebSocket communication.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import WebSocketService from '../services/websocket';

export function useWebSocket(url, options = {}) {
    const [isConnected, setIsConnected] = useState(false);
    const [isReconnecting, setIsReconnecting] = useState(false);
    const [error, setError] = useState(null);
    const [lastMessage, setLastMessage] = useState(null);

    const wsRef = useRef(null);
    const listenersRef = useRef(new Map());

    // Initialize WebSocket
    useEffect(() => {
        if (!url) return;

        const ws = new WebSocketService(url, options);
        wsRef.current = ws;

        // Set up event handlers
        ws.on('connected', () => {
            setIsConnected(true);
            setIsReconnecting(false);
            setError(null);
        });

        ws.on('disconnected', () => {
            setIsConnected(false);
        });

        ws.on('reconnecting', () => {
            setIsReconnecting(true);
        });

        ws.on('reconnect_failed', () => {
            setIsReconnecting(false);
            setError('Connection failed. Please refresh the page.');
        });

        ws.on('error', (err) => {
            setError(err?.message || 'Connection error');
        });

        ws.on('message', (data) => {
            setLastMessage(data);
        });

        // Re-attach any existing listeners
        listenersRef.current.forEach((callback, event) => {
            ws.on(event, callback);
        });

        // Connect
        ws.connect().catch((err) => {
            setError('Failed to connect');
        });

        return () => {
            ws.disconnect();
        };
    }, [url]);

    // Send message
    const send = useCallback((type, data = {}) => {
        if (wsRef.current) {
            wsRef.current.send(type, data);
        }
    }, []);

    // Subscribe to specific message type
    const subscribe = useCallback((event, callback) => {
        listenersRef.current.set(event, callback);

        if (wsRef.current) {
            return wsRef.current.on(event, callback);
        }

        return () => {
            listenersRef.current.delete(event);
        };
    }, []);

    // Disconnect
    const disconnect = useCallback(() => {
        if (wsRef.current) {
            wsRef.current.disconnect();
        }
    }, []);

    // Reconnect
    const reconnect = useCallback(async () => {
        if (wsRef.current) {
            wsRef.current.disconnect();
            await wsRef.current.connect();
        }
    }, []);

    return {
        isConnected,
        isReconnecting,
        error,
        lastMessage,
        send,
        subscribe,
        disconnect,
        reconnect,
    };
}

export default useWebSocket;
