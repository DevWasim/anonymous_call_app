/**
 * WebSocket service for real-time communication.
 * Handles connection, reconnection, and message queuing.
 */

import { TIMEOUTS } from '../utils/constants';

class WebSocketService {
    constructor(url, options = {}) {
        this.url = url;
        this.options = {
            reconnect: true,
            maxReconnectAttempts: 5,
            reconnectDelay: TIMEOUTS.RECONNECT_DELAY,
            ...options,
        };

        this.ws = null;
        this.isConnected = false;
        this.reconnectAttempts = 0;
        this.messageQueue = [];
        this.listeners = new Map();
        this.reconnectTimeout = null;
    }

    /**
     * Connect to WebSocket server.
     */
    connect() {
        return new Promise((resolve, reject) => {
            try {
                this.ws = new WebSocket(this.url);

                this.ws.onopen = () => {
                    this.isConnected = true;
                    this.reconnectAttempts = 0;

                    // Send queued messages
                    this.flushQueue();

                    this.emit('connected');
                    resolve();
                };

                this.ws.onclose = (event) => {
                    this.isConnected = false;
                    this.emit('disconnected', { code: event.code, reason: event.reason });

                    if (this.options.reconnect && !event.wasClean) {
                        this.attemptReconnect();
                    }
                };

                this.ws.onerror = (error) => {
                    this.emit('error', error);
                    if (!this.isConnected) {
                        reject(error);
                    }
                };

                this.ws.onmessage = (event) => {
                    try {
                        const data = JSON.parse(event.data);
                        this.handleMessage(data);
                    } catch (e) {
                        console.error('Failed to parse WebSocket message:', e);
                    }
                };

            } catch (error) {
                reject(error);
            }
        });
    }

    /**
     * Disconnect from WebSocket server.
     */
    disconnect() {
        this.options.reconnect = false;

        if (this.reconnectTimeout) {
            clearTimeout(this.reconnectTimeout);
        }

        if (this.ws) {
            this.ws.close(1000, 'Client disconnect');
            this.ws = null;
        }

        this.isConnected = false;
    }

    /**
     * Send message to server.
     */
    send(type, data = {}) {
        const message = JSON.stringify({ type, ...data });

        if (this.isConnected && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(message);
        } else {
            // Queue message for later
            this.messageQueue.push(message);
        }
    }

    /**
     * Register event listener.
     */
    on(event, callback) {
        if (!this.listeners.has(event)) {
            this.listeners.set(event, new Set());
        }
        this.listeners.get(event).add(callback);

        // Return unsubscribe function
        return () => {
            this.listeners.get(event)?.delete(callback);
        };
    }

    /**
     * Remove event listener.
     */
    off(event, callback) {
        this.listeners.get(event)?.delete(callback);
    }

    /**
     * Emit event to all listeners.
     */
    emit(event, data) {
        this.listeners.get(event)?.forEach(callback => {
            try {
                callback(data);
            } catch (e) {
                console.error(`Error in ${event} listener:`, e);
            }
        });
    }

    /**
     * Handle incoming message.
     */
    handleMessage(data) {
        const { type, ...payload } = data;

        // Emit specific event type
        this.emit(type, payload);

        // Emit generic message event
        this.emit('message', data);
    }

    /**
     * Attempt to reconnect.
     */
    attemptReconnect() {
        if (this.reconnectAttempts >= this.options.maxReconnectAttempts) {
            this.emit('reconnect_failed');
            return;
        }

        this.reconnectAttempts++;
        const delay = this.options.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);

        this.emit('reconnecting', {
            attempt: this.reconnectAttempts,
            maxAttempts: this.options.maxReconnectAttempts,
        });

        this.reconnectTimeout = setTimeout(() => {
            this.connect().catch(() => { });
        }, delay);
    }

    /**
     * Send queued messages.
     */
    flushQueue() {
        while (this.messageQueue.length > 0) {
            const message = this.messageQueue.shift();
            this.ws.send(message);
        }
    }

    /**
     * Get connection state.
     */
    getState() {
        if (!this.ws) return 'closed';

        switch (this.ws.readyState) {
            case WebSocket.CONNECTING: return 'connecting';
            case WebSocket.OPEN: return 'open';
            case WebSocket.CLOSING: return 'closing';
            case WebSocket.CLOSED: return 'closed';
            default: return 'unknown';
        }
    }
}

export default WebSocketService;
