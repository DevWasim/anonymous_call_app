/**
 * Custom hook for WebRTC functionality.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import WebRTCService from '../services/webrtc';
import { getMediaConstraints } from '../utils/helpers';

export function useWebRTC(mode = 'video') {
    const [localStream, setLocalStream] = useState(null);
    const [remoteStream, setRemoteStream] = useState(null);
    const [connectionState, setConnectionState] = useState('new');
    const [isAudioEnabled, setIsAudioEnabled] = useState(true);
    const [isVideoEnabled, setIsVideoEnabled] = useState(mode === 'video');
    const [error, setError] = useState(null);

    const webrtcRef = useRef(null);
    const onIceCandidateRef = useRef(null);

    // Initialize WebRTC service
    useEffect(() => {
        const webrtc = new WebRTCService({ mode });
        webrtcRef.current = webrtc;

        // Set up callbacks
        webrtc.onLocalStream = (stream) => {
            setLocalStream(stream);
        };

        webrtc.onRemoteStream = (stream) => {
            setRemoteStream(stream);
        };

        webrtc.onConnectionStateChange = (state) => {
            setConnectionState(state);
        };

        webrtc.onError = (type, err) => {
            setError({ type, message: err?.message || type });
        };

        // Initialize and get config
        webrtc.initialize();

        return () => {
            webrtc.disconnect();
        };
    }, [mode]);

    // Set ICE candidate callback
    const setOnIceCandidate = useCallback((callback) => {
        onIceCandidateRef.current = callback;
        if (webrtcRef.current) {
            webrtcRef.current.onIceCandidate = callback;
        }
    }, []);

    // Start local media
    const startLocalMedia = useCallback(async () => {
        if (!webrtcRef.current) return null;

        try {
            const constraints = getMediaConstraints(mode);
            const stream = await webrtcRef.current.getLocalStream(constraints);
            setIsAudioEnabled(true);
            setIsVideoEnabled(mode === 'video');
            return stream;
        } catch (err) {
            setError({ type: 'media_error', message: err.message });
            throw err;
        }
    }, [mode]);

    // Create peer connection
    const createPeerConnection = useCallback(() => {
        if (!webrtcRef.current) return null;

        const pc = webrtcRef.current.createPeerConnection();

        // Re-attach ICE candidate callback
        if (onIceCandidateRef.current) {
            webrtcRef.current.onIceCandidate = onIceCandidateRef.current;
        }

        return pc;
    }, []);

    // Create offer
    const createOffer = useCallback(async () => {
        if (!webrtcRef.current) return null;
        return webrtcRef.current.createOffer();
    }, []);

    // Handle offer
    const handleOffer = useCallback(async (sdp) => {
        if (!webrtcRef.current) return null;
        return webrtcRef.current.handleOffer(sdp);
    }, []);

    // Handle answer
    const handleAnswer = useCallback(async (sdp) => {
        if (!webrtcRef.current) return;
        await webrtcRef.current.handleAnswer(sdp);
    }, []);

    // Add ICE candidate
    const addIceCandidate = useCallback(async (candidate) => {
        if (!webrtcRef.current) return;
        await webrtcRef.current.addIceCandidate(candidate);
    }, []);

    // Toggle audio
    const toggleAudio = useCallback(() => {
        if (!webrtcRef.current) return;
        const enabled = !isAudioEnabled;
        webrtcRef.current.toggleAudio(enabled);
        setIsAudioEnabled(enabled);
        return enabled;
    }, [isAudioEnabled]);

    // Toggle video
    const toggleVideo = useCallback(() => {
        if (!webrtcRef.current || mode !== 'video') return;
        const enabled = !isVideoEnabled;
        webrtcRef.current.toggleVideo(enabled);
        setIsVideoEnabled(enabled);
        return enabled;
    }, [isVideoEnabled, mode]);

    // Disconnect
    const disconnect = useCallback(() => {
        if (webrtcRef.current) {
            webrtcRef.current.disconnect();
        }
        setLocalStream(null);
        setRemoteStream(null);
        setConnectionState('closed');
    }, []);

    // Close peer connection only (keep local stream)
    const closePeerConnection = useCallback(() => {
        if (webrtcRef.current) {
            webrtcRef.current.closePeerConnection();
        }
        setRemoteStream(null);
        setConnectionState('closed');
    }, []);

    // Clear error
    const clearError = useCallback(() => {
        setError(null);
    }, []);

    return {
        localStream,
        remoteStream,
        connectionState,
        isAudioEnabled,
        isVideoEnabled,
        error,
        startLocalMedia,
        createPeerConnection,
        createOffer,
        handleOffer,
        handleAnswer,
        addIceCandidate,
        setOnIceCandidate,
        toggleAudio,
        toggleVideo,
        disconnect,
        closePeerConnection,
        clearError,
        isConnected: connectionState === 'connected',
        isConnecting: connectionState === 'connecting',
    };
}

export default useWebRTC;
