/**
 * Audio Room page - Audio-only chat experience.
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSession } from '../context/SessionContext';
import { useMatchmaking } from '../hooks/useMatchmaking';
import { useWebRTC } from '../hooks/useWebRTC';
import { useWebSocket } from '../hooks/useWebSocket';
import { WS_ENDPOINTS } from '../utils/constants';
import { getAvatarGradient } from '../utils/helpers';
import ChatControls from '../components/chat/ChatControls';
import Modal from '../components/common/Modal';
import Spinner from '../components/common/Spinner';
import './AudioRoom.css';

function AudioRoom() {
    const navigate = useNavigate();
    const { sessionId } = useSession();
    const audioRef = useRef(null);

    const [showReportModal, setShowReportModal] = useState(false);
    const [connectionStatus, setConnectionStatus] = useState('initializing');
    const [callDuration, setCallDuration] = useState(0);

    // Matchmaking hook
    const {
        isConnected: isMatchmakingConnected,
        roomId,
        isInitiator,
        isSearching,
        isMatched,
        partnerDisconnected,
        startSearching,
        skip,
        fullDisconnect,
    } = useMatchmaking();

    // WebRTC hook
    const {
        localStream,
        remoteStream,
        connectionState,
        isAudioEnabled,
        startLocalMedia,
        createPeerConnection,
        createOffer,
        handleOffer,
        handleAnswer,
        addIceCandidate,
        setOnIceCandidate,
        toggleAudio,
        disconnect: disconnectRTC,
        closePeerConnection,
    } = useWebRTC('audio');

    // Signaling WebSocket
    const signalingUrl = roomId && sessionId
        ? `${WS_ENDPOINTS.SIGNALING(roomId)}?session_id=${sessionId}`
        : null;

    const {
        isConnected: isSignalingConnected,
        send: sendSignal,
        subscribe: subscribeSignal,
    } = useWebSocket(signalingUrl, { reconnect: false });

    // Initialize local media
    useEffect(() => {
        const initMedia = async () => {
            try {
                await startLocalMedia();
                setConnectionStatus('ready');
            } catch (err) {
                setConnectionStatus('media_error');
            }
        };

        initMedia();

        return () => {
            disconnectRTC();
            fullDisconnect();
        };
    }, []);

    // Attach remote audio
    useEffect(() => {
        if (remoteStream && audioRef.current) {
            audioRef.current.srcObject = remoteStream;
        }
    }, [remoteStream]);

    // Start searching
    useEffect(() => {
        if (connectionStatus === 'ready' && isMatchmakingConnected && !isSearching && !isMatched) {
            startSearching('audio');
        }
    }, [connectionStatus, isMatchmakingConnected, isSearching, isMatched]);

    // Call duration timer
    useEffect(() => {
        let timer;
        if (isMatched && connectionState === 'connected') {
            timer = setInterval(() => {
                setCallDuration(d => d + 1);
            }, 1000);
        } else {
            setCallDuration(0);
        }

        return () => clearInterval(timer);
    }, [isMatched, connectionState]);

    // Handle signaling
    useEffect(() => {
        if (!isSignalingConnected || !roomId) return;

        setOnIceCandidate((candidate) => {
            sendSignal('ice-candidate', { candidate });
        });

        const unsubPeerReady = subscribeSignal('peer_ready', async () => {
            if (isInitiator) {
                createPeerConnection();
                const offer = await createOffer();
                sendSignal('offer', { sdp: offer.sdp });
            }
        });

        const unsubOffer = subscribeSignal('offer', async (data) => {
            createPeerConnection();
            const answer = await handleOffer(data.sdp);
            sendSignal('answer', { sdp: answer.sdp });
        });

        const unsubAnswer = subscribeSignal('answer', async (data) => {
            await handleAnswer(data.sdp);
        });

        const unsubIce = subscribeSignal('ice-candidate', async (data) => {
            await addIceCandidate(data.candidate);
        });

        const unsubHangup = subscribeSignal('hangup', () => {
            closePeerConnection();
        });

        return () => {
            unsubPeerReady?.();
            unsubOffer?.();
            unsubAnswer?.();
            unsubIce?.();
            unsubHangup?.();
        };
    }, [isSignalingConnected, roomId, isInitiator]);

    // Handle partner disconnect
    useEffect(() => {
        if (partnerDisconnected) {
            closePeerConnection();
        }
    }, [partnerDisconnected]);

    const handleSkip = useCallback(() => {
        sendSignal('hangup');
        closePeerConnection();
        skip();
    }, [sendSignal, closePeerConnection, skip]);

    const handleDisconnect = useCallback(() => {
        sendSignal?.('hangup');
        disconnectRTC();
        fullDisconnect();
        navigate('/');
    }, [sendSignal, disconnectRTC, fullDisconnect, navigate]);

    const formatDuration = (seconds) => {
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${mins}:${secs.toString().padStart(2, '0')}`;
    };

    return (
        <div className="audio-room">
            <audio ref={audioRef} autoPlay />

            <div className="audio-content">
                {/* Partner Avatar */}
                <div className="partner-section">
                    {isMatched && connectionState === 'connected' ? (
                        <div className="partner-connected">
                            <div
                                className="partner-avatar"
                                style={{ background: getAvatarGradient(roomId || 'default') }}
                            >
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                                    <circle cx="12" cy="7" r="4" />
                                </svg>
                            </div>
                            <div className="audio-wave">
                                <span></span>
                                <span></span>
                                <span></span>
                                <span></span>
                                <span></span>
                            </div>
                            <p className="call-duration">{formatDuration(callDuration)}</p>
                        </div>
                    ) : isSearching || partnerDisconnected ? (
                        <div className="searching-state">
                            <Spinner size="xl" />
                            <h3>{partnerDisconnected ? 'Partner Left' : 'Finding someone...'}</h3>
                            <p>Please wait</p>
                        </div>
                    ) : connectionStatus === 'media_error' ? (
                        <div className="error-state">
                            <div className="error-icon">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <circle cx="12" cy="12" r="10" />
                                    <line x1="15" y1="9" x2="9" y2="15" />
                                    <line x1="9" y1="9" x2="15" y2="15" />
                                </svg>
                            </div>
                            <h3>Microphone Access Required</h3>
                            <p>Please allow microphone access</p>
                            <button className="btn btn-primary" onClick={() => window.location.reload()}>
                                Try Again
                            </button>
                        </div>
                    ) : null}
                </div>

                {/* Self indicator */}
                <div className="self-indicator">
                    <div className={`mic-status ${isAudioEnabled ? 'active' : 'muted'}`}>
                        {isAudioEnabled ? (
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
                                <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                            </svg>
                        ) : (
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <line x1="1" y1="1" x2="23" y2="23" />
                                <path d="M9 9v3a3 3 0 0 0 5.12 2.12M15 9.34V4a3 3 0 0 0-5.94-.6" />
                            </svg>
                        )}
                    </div>
                    <span>{isAudioEnabled ? 'Microphone on' : 'Microphone muted'}</span>
                </div>
            </div>

            {/* Controls */}
            <ChatControls
                mode="audio"
                isAudioEnabled={isAudioEnabled}
                isVideoEnabled={false}
                onToggleAudio={toggleAudio}
                onToggleVideo={() => { }}
                onSkip={handleSkip}
                onDisconnect={handleDisconnect}
                onReport={() => setShowReportModal(true)}
                disabled={!isMatched}
            />

            {/* Report Modal */}
            <Modal
                isOpen={showReportModal}
                onClose={() => setShowReportModal(false)}
                title="Report User"
            >
                <p>Report this user for inappropriate behavior.</p>
                <div className="report-options">
                    <button className="btn btn-secondary w-full">Harassment</button>
                    <button className="btn btn-secondary w-full">Inappropriate Content</button>
                    <button className="btn btn-secondary w-full">Other</button>
                </div>
                <button className="btn btn-ghost w-full mt-4" onClick={() => setShowReportModal(false)}>
                    Cancel
                </button>
            </Modal>
        </div>
    );
}

export default AudioRoom;
