/**
 * API service for REST endpoints.
 */

import { API_ENDPOINTS } from '../utils/constants';

class ApiService {
    constructor(baseUrl = '') {
        this.baseUrl = baseUrl;
    }

    /**
     * Make HTTP request.
     */
    async request(url, options = {}) {
        const defaultOptions = {
            credentials: 'include',
            headers: {
                'Content-Type': 'application/json',
                ...options.headers,
            },
        };

        const response = await fetch(url, { ...defaultOptions, ...options });

        if (!response.ok) {
            const error = new Error(`HTTP ${response.status}`);
            error.status = response.status;
            try {
                error.data = await response.json();
            } catch {
                error.data = null;
            }
            throw error;
        }

        return response.json();
    }

    // Health check
    async healthCheck() {
        return this.request(API_ENDPOINTS.HEALTH);
    }

    // WebRTC config
    async getWebRTCConfig() {
        return this.request(API_ENDPOINTS.WEBRTC_CONFIG);
    }

    // Submit report
    async submitReport(data) {
        return this.request(API_ENDPOINTS.REPORT, {
            method: 'POST',
            body: JSON.stringify(data),
        });
    }

    // Admin endpoints
    admin = {
        login: async (username, password) => {
            return this.request(API_ENDPOINTS.ADMIN.LOGIN, {
                method: 'POST',
                body: JSON.stringify({ username, password }),
            });
        },

        logout: async () => {
            return this.request(API_ENDPOINTS.ADMIN.LOGOUT, {
                method: 'POST',
            });
        },

        getMe: async () => {
            return this.request(API_ENDPOINTS.ADMIN.ME);
        },

        getLiveStats: async () => {
            return this.request(API_ENDPOINTS.ADMIN.LIVE_STATS);
        },

        getReports: async (params = {}) => {
            const query = new URLSearchParams(params).toString();
            return this.request(`${API_ENDPOINTS.ADMIN.REPORTS}?${query}`);
        },

        updateReport: async (id, data) => {
            return this.request(`${API_ENDPOINTS.ADMIN.REPORTS}${id}/`, {
                method: 'PATCH',
                body: JSON.stringify(data),
            });
        },

        reviewReport: async (id, notes = '') => {
            return this.request(`${API_ENDPOINTS.ADMIN.REPORTS}${id}/review/`, {
                method: 'POST',
                body: JSON.stringify({ notes }),
            });
        },

        dismissReport: async (id, notes = '') => {
            return this.request(`${API_ENDPOINTS.ADMIN.REPORTS}${id}/dismiss/`, {
                method: 'POST',
                body: JSON.stringify({ notes }),
            });
        },

        getBans: async (params = {}) => {
            const query = new URLSearchParams(params).toString();
            return this.request(`${API_ENDPOINTS.ADMIN.BANS}?${query}`);
        },

        createBan: async (data) => {
            return this.request(API_ENDPOINTS.ADMIN.BANS, {
                method: 'POST',
                body: JSON.stringify(data),
            });
        },

        liftBan: async (id) => {
            return this.request(`${API_ENDPOINTS.ADMIN.BANS}${id}/lift/`, {
                method: 'POST',
            });
        },

        getSessions: async (params = {}) => {
            const query = new URLSearchParams(params).toString();
            return this.request(`${API_ENDPOINTS.ADMIN.SESSIONS}?${query}`);
        },

        forceDisconnect: async (sessionId, reason = '') => {
            return this.request(API_ENDPOINTS.ADMIN.FORCE_DISCONNECT, {
                method: 'POST',
                body: JSON.stringify({ session_id: sessionId, reason }),
            });
        },
    };
}

export default new ApiService();
