/**
 * Admin Context for managing admin authentication and state.
 */

import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';
import { STORAGE_KEYS } from '../utils/constants';

const AdminContext = createContext(null);

export function AdminProvider({ children }) {
    const [admin, setAdmin] = useState(null);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState(null);
    const navigate = useNavigate();

    // Check authentication on mount
    useEffect(() => {
        checkAuth();
    }, []);

    // Check if admin is authenticated
    const checkAuth = async () => {
        try {
            const sessionKey = localStorage.getItem(STORAGE_KEYS.ADMIN_TOKEN);

            if (!sessionKey) {
                setIsLoading(false);
                return;
            }

            const user = await api.admin.getMe();
            setAdmin(user);
        } catch (error) {
            localStorage.removeItem(STORAGE_KEYS.ADMIN_TOKEN);
            setAdmin(null);
        } finally {
            setIsLoading(false);
        }
    };

    // Login
    const login = useCallback(async (username, password) => {
        setIsLoading(true);
        setError(null);

        try {
            const response = await api.admin.login(username, password);

            if (response.session_key) {
                localStorage.setItem(STORAGE_KEYS.ADMIN_TOKEN, response.session_key);
            }

            setAdmin(response.user);
            navigate('/secure-admin-panel/dashboard');
            return true;
        } catch (error) {
            const message = error.data?.error || 'Login failed. Please try again.';
            setError(message);
            return false;
        } finally {
            setIsLoading(false);
        }
    }, [navigate]);

    // Logout
    const logout = useCallback(async () => {
        try {
            await api.admin.logout();
        } catch (error) {
            console.error('Logout error:', error);
        } finally {
            localStorage.removeItem(STORAGE_KEYS.ADMIN_TOKEN);
            setAdmin(null);
            navigate('/secure-admin-panel/login');
        }
    }, [navigate]);

    // Clear error
    const clearError = useCallback(() => {
        setError(null);
    }, []);

    const value = {
        admin,
        isLoading,
        error,
        isAuthenticated: !!admin,
        login,
        logout,
        clearError,
    };

    return (
        <AdminContext.Provider value={value}>
            {children}
        </AdminContext.Provider>
    );
}

export function useAdmin() {
    const context = useContext(AdminContext);
    if (!context) {
        throw new Error('useAdmin must be used within an AdminProvider');
    }
    return context;
}

export default AdminContext;
