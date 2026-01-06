/**
 * Application constants and configuration.
 */

// API endpoints
export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';
export const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws';

// WebSocket endpoints
export const WS_ENDPOINTS = {
    MATCHMAKING: `${WS_URL}/matchmaking/`,
    SIGNALING: (roomId) => `${WS_URL}/signaling/${roomId}/`,
    CHAT: (roomId) => `${WS_URL}/chat/${roomId}/`,
    ADMIN_STATS: `${WS_URL}/admin/stats/`,
    ADMIN_NOTIFICATIONS: `${WS_URL}/admin/notifications/`,
};

// API endpoints
export const API_ENDPOINTS = {
    HEALTH: `${API_URL}/health/`,
    WEBRTC_CONFIG: `${API_URL}/webrtc-config/`,
    REPORT: `${API_URL}/report/`,
    ADMIN: {
        LOGIN: `http://localhost:8000/secure-admin-panel/api/auth/login/`,
        LOGOUT: `http://localhost:8000/secure-admin-panel/api/auth/logout/`,
        ME: `http://localhost:8000/secure-admin-panel/api/auth/me/`,
        LIVE_STATS: `http://localhost:8000/secure-admin-panel/api/live-stats/`,
        REPORTS: `http://localhost:8000/secure-admin-panel/api/reports/`,
        BANS: `http://localhost:8000/secure-admin-panel/api/bans/`,
        SESSIONS: `http://localhost:8000/secure-admin-panel/api/sessions/`,
        FORCE_DISCONNECT: `http://localhost:8000/secure-admin-panel/api/force-disconnect/`,
    },
};

// Chat modes
export const CHAT_MODES = {
    VIDEO: 'video',
    AUDIO: 'audio',
    TEXT: 'text',
};

// Connection states
export const CONNECTION_STATES = {
    DISCONNECTED: 'disconnected',
    CONNECTING: 'connecting',
    CONNECTED: 'connected',
    SEARCHING: 'searching',
    MATCHED: 'matched',
    IN_CALL: 'in_call',
    ERROR: 'error',
};

// WebRTC configuration (fallback)
export const DEFAULT_RTC_CONFIG = {
    iceServers: [
        { urls: 'stun:stun.l.google.com:19302' },
        { urls: 'stun:stun1.l.google.com:19302' },
    ],
    iceCandidatePoolSize: 10,
};

// Report reasons
export const REPORT_REASONS = [
    { value: 'harassment', label: 'Harassment' },
    { value: 'inappropriate_content', label: 'Inappropriate Content' },
    { value: 'spam', label: 'Spam' },
    { value: 'hate_speech', label: 'Hate Speech' },
    { value: 'underage', label: 'Underage User' },
    { value: 'illegal_activity', label: 'Illegal Activity' },
    { value: 'other', label: 'Other' },
];

// Local storage keys
export const STORAGE_KEYS = {
    SESSION_ID: 'anon_session_id',
    ADMIN_TOKEN: 'admin_session_key',
};

// Timeouts (in milliseconds)
export const TIMEOUTS = {
    RECONNECT_DELAY: 2000,
    ICE_GATHERING: 5000,
    CONNECTION_TIMEOUT: 30000,
};
