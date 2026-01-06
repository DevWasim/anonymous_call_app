/**
 * Utility helper functions.
 */

import { v4 as uuidv4 } from 'uuid';
import { STORAGE_KEYS } from './constants';

/**
 * Generate or retrieve session ID.
 * Session ID persists in sessionStorage for the current tab.
 */
export function getSessionId() {
    let sessionId = sessionStorage.getItem(STORAGE_KEYS.SESSION_ID);

    if (!sessionId) {
        sessionId = uuidv4();
        sessionStorage.setItem(STORAGE_KEYS.SESSION_ID, sessionId);
    }

    return sessionId;
}

/**
 * Clear session ID.
 */
export function clearSessionId() {
    sessionStorage.removeItem(STORAGE_KEYS.SESSION_ID);
}

/**
 * Format timestamp to human-readable time.
 */
export function formatTime(timestamp) {
    const date = new Date(timestamp);
    return date.toLocaleTimeString('en-US', {
        hour: '2-digit',
        minute: '2-digit',
    });
}

/**
 * Format duration in seconds to human-readable format.
 */
export function formatDuration(seconds) {
    if (seconds < 60) {
        return `${seconds}s`;
    }

    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;

    if (minutes < 60) {
        return `${minutes}m ${remainingSeconds}s`;
    }

    const hours = Math.floor(minutes / 60);
    const remainingMinutes = minutes % 60;

    return `${hours}h ${remainingMinutes}m`;
}

/**
 * Format large numbers with K, M suffixes.
 */
export function formatNumber(num) {
    if (num >= 1000000) {
        return (num / 1000000).toFixed(1) + 'M';
    }
    if (num >= 1000) {
        return (num / 1000).toFixed(1) + 'K';
    }
    return num.toString();
}

/**
 * Debounce function.
 */
export function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

/**
 * Throttle function.
 */
export function throttle(func, limit) {
    let inThrottle;
    return function executedFunction(...args) {
        if (!inThrottle) {
            func(...args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

/**
 * Check if browser supports required WebRTC features.
 */
export function checkWebRTCSupport() {
    const hasGetUserMedia = !!(
        navigator.mediaDevices &&
        navigator.mediaDevices.getUserMedia
    );
    const hasRTCPeerConnection = !!window.RTCPeerConnection;

    return {
        supported: hasGetUserMedia && hasRTCPeerConnection,
        getUserMedia: hasGetUserMedia,
        peerConnection: hasRTCPeerConnection,
    };
}

/**
 * Get media constraints for different modes.
 */
export function getMediaConstraints(mode) {
    switch (mode) {
        case 'video':
            return {
                video: {
                    width: { ideal: 1280 },
                    height: { ideal: 720 },
                    facingMode: 'user',
                },
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true,
                },
            };
        case 'audio':
            return {
                video: false,
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true,
                },
            };
        default:
            return { video: false, audio: false };
    }
}

/**
 * Safely parse JSON.
 */
export function safeJsonParse(str, fallback = null) {
    try {
        return JSON.parse(str);
    } catch {
        return fallback;
    }
}

/**
 * Truncate text with ellipsis.
 */
export function truncate(str, length = 50) {
    if (!str || str.length <= length) return str;
    return str.slice(0, length) + '...';
}

/**
 * Copy text to clipboard.
 */
export async function copyToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        return true;
    } catch {
        return false;
    }
}

/**
 * Generate random avatar gradient.
 */
export function getAvatarGradient(id) {
    const gradients = [
        'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
        'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)',
        'linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)',
        'linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)',
        'linear-gradient(135deg, #fa709a 0%, #fee140 100%)',
        'linear-gradient(135deg, #a8edea 0%, #fed6e3 100%)',
    ];

    const index = id.charCodeAt(0) % gradients.length;
    return gradients[index];
}
