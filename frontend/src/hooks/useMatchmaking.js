/**
 * Custom hook for matchmaking functionality.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { useSession } from '../context/SessionContext';
import { useWebSocket } from './useWebSocket';
import { WS_ENDPOINTS, CONNECTION_STATES } from '../utils/constants';

export function useMatchmaking() {
    const { sessionId, updateConnectionState, joinRoom, leaveRoom } = useSession();

    const [status, setStatus] = useState('idle');
    const [mode, setMode] = useState(null);
    const [roomId, setRoomId] = useState(null);
    const [isInitiator, setIsInitiator] = useState(false);
    const [partnerDisconnected, setPartnerDisconnected] = useState(false);

    const wsUrl = sessionId
        ? `${WS_ENDPOINTS.MATCHMAKING}?session_id=${sessionId}`
        : null;

    const { isConnected, send, subscribe, disconnect } = useWebSocket(wsUrl);

    // Set up message handlers
    useEffect(() => {
        if (!isConnected) return;

        const unsubStatus = subscribe('status', (data) => {
            setStatus(data.status);

            if (data.status === 'searching') {
                updateConnectionState(CONNECTION_STATES.SEARCHING);
            } else if (data.status === 'queued') {
                updateConnectionState(CONNECTION_STATES.SEARCHING);
            } else if (data.status === 'idle') {
                updateConnectionState(CONNECTION_STATES.CONNECTED);
            }
        });

        const unsubMatched = subscribe('matched', (data) => {
            setStatus('matched');
            setRoomId(data.room_id);
            setIsInitiator(data.is_initiator);
            setPartnerDisconnected(false);
            joinRoom(data.room_id, data.mode);
            updateConnectionState(CONNECTION_STATES.MATCHED);
        });

        const unsubPartnerDisconnected = subscribe('partner_disconnected', () => {
            setPartnerDisconnected(true);
            setRoomId(null);
            setStatus('idle');
            leaveRoom();
        });

        const unsubPartnerSkipped = subscribe('partner_skipped', () => {
            setPartnerDisconnected(true);
            setRoomId(null);
            setStatus('idle');
            leaveRoom();
        });

        const unsubConnected = subscribe('connected', (data) => {
            updateConnectionState(CONNECTION_STATES.CONNECTED);
        });

        return () => {
            unsubStatus?.();
            unsubMatched?.();
            unsubPartnerDisconnected?.();
            unsubPartnerSkipped?.();
            unsubConnected?.();
        };
    }, [isConnected, subscribe, updateConnectionState, joinRoom, leaveRoom]);

    // Start searching
    const startSearching = useCallback((chatMode) => {
        if (!isConnected) return;

        setMode(chatMode);
        setPartnerDisconnected(false);
        send('join_queue', { mode: chatMode });
    }, [isConnected, send]);

    // Stop searching
    const stopSearching = useCallback(() => {
        if (!isConnected) return;

        send('leave_queue');
        setStatus('idle');
        setMode(null);
        updateConnectionState(CONNECTION_STATES.CONNECTED);
    }, [isConnected, send, updateConnectionState]);

    // Skip current partner
    const skip = useCallback(() => {
        if (!isConnected || !roomId) return;

        send('skip');
        setRoomId(null);
        setPartnerDisconnected(false);
    }, [isConnected, send, roomId]);

    // Disconnect from room
    const disconnectRoom = useCallback(() => {
        if (!isConnected) return;

        send('disconnect_room');
        setRoomId(null);
        setStatus('idle');
        setMode(null);
        leaveRoom();
    }, [isConnected, send, leaveRoom]);

    // Full disconnect
    const fullDisconnect = useCallback(() => {
        disconnect();
        setRoomId(null);
        setStatus('idle');
        setMode(null);
        leaveRoom();
    }, [disconnect, leaveRoom]);

    return {
        isConnected,
        status,
        mode,
        roomId,
        isInitiator,
        partnerDisconnected,
        isSearching: status === 'searching' || status === 'queued',
        isMatched: status === 'matched' && !!roomId,
        startSearching,
        stopSearching,
        skip,
        disconnectRoom,
        fullDisconnect,
    };
}

export default useMatchmaking;
