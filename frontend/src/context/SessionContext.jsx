/**
 * Session Context for managing anonymous user sessions.
 */

import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { getSessionId, clearSessionId } from '../utils/helpers';
import { CONNECTION_STATES } from '../utils/constants';

const SessionContext = createContext(null);

export function SessionProvider({ children }) {
    const [sessionId, setSessionId] = useState(null);
    const [connectionState, setConnectionState] = useState(CONNECTION_STATES.DISCONNECTED);
    const [currentRoom, setCurrentRoom] = useState(null);
    const [currentMode, setCurrentMode] = useState(null);
    const [error, setError] = useState(null);

    // Initialize session ID on mount
    useEffect(() => {
        const id = getSessionId();
        setSessionId(id);
    }, []);

    // Reset session
    const resetSession = useCallback(() => {
        clearSessionId();
        const newId = getSessionId();
        setSessionId(newId);
        setConnectionState(CONNECTION_STATES.DISCONNECTED);
        setCurrentRoom(null);
        setCurrentMode(null);
        setError(null);
    }, []);

    // Update connection state
    const updateConnectionState = useCallback((state) => {
        setConnectionState(state);

        // Clear room if disconnected
        if (state === CONNECTION_STATES.DISCONNECTED) {
            setCurrentRoom(null);
        }
    }, []);

    // Join room
    const joinRoom = useCallback((roomId, mode) => {
        setCurrentRoom(roomId);
        setCurrentMode(mode);
        setConnectionState(CONNECTION_STATES.MATCHED);
    }, []);

    // Leave room
    const leaveRoom = useCallback(() => {
        setCurrentRoom(null);
        setCurrentMode(null);
        setConnectionState(CONNECTION_STATES.DISCONNECTED);
    }, []);

    // Set error
    const handleError = useCallback((errorMessage) => {
        setError(errorMessage);
        setConnectionState(CONNECTION_STATES.ERROR);
    }, []);

    // Clear error
    const clearError = useCallback(() => {
        setError(null);
        if (connectionState === CONNECTION_STATES.ERROR) {
            setConnectionState(CONNECTION_STATES.DISCONNECTED);
        }
    }, [connectionState]);

    const value = {
        sessionId,
        connectionState,
        currentRoom,
        currentMode,
        error,
        resetSession,
        updateConnectionState,
        joinRoom,
        leaveRoom,
        handleError,
        clearError,
        isConnected: connectionState === CONNECTION_STATES.CONNECTED ||
            connectionState === CONNECTION_STATES.MATCHED ||
            connectionState === CONNECTION_STATES.IN_CALL,
        isSearching: connectionState === CONNECTION_STATES.SEARCHING,
        isInRoom: !!currentRoom,
    };

    return (
        <SessionContext.Provider value={value}>
            {children}
        </SessionContext.Provider>
    );
}

export function useSession() {
    const context = useContext(SessionContext);
    if (!context) {
        throw new Error('useSession must be used within a SessionProvider');
    }
    return context;
}

export default SessionContext;
