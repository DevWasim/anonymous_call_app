/**
 * Video Room page - Full video chat experience.
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSession } from '../context/SessionContext';
import { useMatchmaking } from '../hooks/useMatchmaking';
import { useWebRTC } from '../hooks/useWebRTC';
import { useWebSocket } from '../hooks/useWebSocket';
import { WS_ENDPOINTS } from '../utils/constants';
import ChatControls from '../components/chat/ChatControls';
import Modal from '../components/common/Modal';
import Spinner from '../components/common/Spinner';
import './VideoRoom.css';

function VideoRoom() {
    const navigate = useNavigate();
    const { sessionId } = useSession();
    const localVideoRef = useRef(null);
    const remoteVideoRef = useRef(null);

    const [showReportModal, setShowReportModal] = useState(false);
    const [connectionStatus, setConnectionStatus] = useState('initializing');

    // Matchmaking hook
    const {
        isConnected: isMatchmakingConnected,
        status: matchStatus,
        roomId,
        isInitiator,
        isSearching,
        isMatched,
        partnerDisconnected,
        startSearching,
        skip,
        disconnectRoom,
        fullDisconnect,
    } = useMatchmaking();

    // WebRTC hook
    const {
        localStream,
        remoteStream,
        connectionState,
        isAudioEnabled,
        isVideoEnabled,
        startLocalMedia,
        createPeerConnection,
        createOffer,
        handleOffer,
        handleAnswer,
        addIceCandidate,
        setOnIceCandidate,
        toggleAudio,
        toggleVideo,
        disconnect: disconnectRTC,
        closePeerConnection,
    } = useWebRTC('video');

    // Signaling WebSocket (only when matched)
    const signalingUrl = roomId && sessionId
        ? `${WS_ENDPOINTS.SIGNALING(roomId)}?session_id=${sessionId}`
        : null;

    const {
        isConnected: isSignalingConnected,
        send: sendSignal,
        subscribe: subscribeSignal,
    } = useWebSocket(signalingUrl, { reconnect: false });

    // Initialize local media on mount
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

    // Attach local stream to video element
    useEffect(() => {
        if (localStream && localVideoRef.current) {
            localVideoRef.current.srcObject = localStream;
        }
    }, [localStream]);

    // Attach remote stream to video element
    useEffect(() => {
        if (remoteStream && remoteVideoRef.current) {
            remoteVideoRef.current.srcObject = remoteStream;
        }
    }, [remoteStream]);

    // Start searching when ready
    useEffect(() => {
        if (connectionStatus === 'ready' && isMatchmakingConnected && !isSearching && !isMatched) {
            startSearching('video');
        }
    }, [connectionStatus, isMatchmakingConnected, isSearching, isMatched]);

    // Handle signaling when matched
    useEffect(() => {
        if (!isSignalingConnected || !roomId) return;

        // Set up ICE candidate handler
        setOnIceCandidate((candidate) => {
            sendSignal('ice-candidate', { candidate });
        });

        // Subscribe to signaling events
        const unsubPeerReady = subscribeSignal('peer_ready', async () => {
            if (isInitiator) {
                // Create and send offer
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

        const unsubPeerDisconnected = subscribeSignal('peer_disconnected', () => {
            closePeerConnection();
        });

        return () => {
            unsubPeerReady?.();
            unsubOffer?.();
            unsubAnswer?.();
            unsubIce?.();
            unsubHangup?.();
            unsubPeerDisconnected?.();
        };
    }, [isSignalingConnected, roomId, isInitiator]);

    // Handle partner disconnection
    useEffect(() => {
        if (partnerDisconnected) {
            closePeerConnection();
            setConnectionStatus('partner_left');

            // Auto-restart searching after delay
            setTimeout(() => {
                if (connectionStatus !== 'media_error') {
                    setConnectionStatus('ready');
                }
            }, 2000);
        }
    }, [partnerDisconnected]);

    // Handle skip
    const handleSkip = useCallback(() => {
        sendSignal('hangup');
        closePeerConnection();
        skip();
    }, [sendSignal, closePeerConnection, skip]);

    // Handle disconnect
    const handleDisconnect = useCallback(() => {
        sendSignal?.('hangup');
        disconnectRTC();
        fullDisconnect();
        navigate('/');
    }, [sendSignal, disconnectRTC, fullDisconnect, navigate]);

    // Render status message
    const renderStatus = () => {
        if (connectionStatus === 'media_error') {
            return (
                <div className="status-overlay error">
                    <div className="status-icon">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <circle cx="12" cy="12" r="10" />
                            <line x1="15" y1="9" x2="9" y2="15" />
                            <line x1="9" y1="9" x2="15" y2="15" />
                        </svg>
                    </div>
                    <h3>Camera Access Required</h3>
                    <p>Please allow camera and microphone access to use video chat.</p>
                    <button className="btn btn-primary" onClick={() => window.location.reload()}>
                        Try Again
                    </button>
                </div>
            );
        }

        if (isSearching) {
            return (
                <div className="status-overlay">
                    <Spinner size="xl" />
                    <h3>Looking for someone...</h3>
                    <p>Please wait while we find you a partner</p>
                </div>
            );
        }

        if (partnerDisconnected) {
            return (
                <div className="status-overlay">
                    <Spinner size="xl" />
                    <h3>Partner Disconnected</h3>
                    <p>Finding a new partner...</p>
                </div>
            );
        }

        return null;
    };

    return (
        <div className="video-room">
            <div className="video-container-wrapper">
                {/* Remote Video */}
                <div className="video-container remote">
                    <video
                        ref={remoteVideoRef}
                        autoPlay
                        playsInline
                    />
                    {renderStatus()}
                </div>

                {/* Local Video */}
                <div className="video-container local">
                    <video
                        ref={localVideoRef}
                        autoPlay
                        playsInline
                        muted
                    />
                    {!isVideoEnabled && (
                        <div className="video-disabled">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <path d="M16 16v1a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2m5.66 0H14a2 2 0 0 1 2 2v3.34l1 1L23 7v10" />
                                <line x1="1" y1="1" x2="23" y2="23" />
                            </svg>
                        </div>
                    )}
                </div>
            </div>

            {/* Controls */}
            <ChatControls
                mode="video"
                isAudioEnabled={isAudioEnabled}
                isVideoEnabled={isVideoEnabled}
                onToggleAudio={toggleAudio}
                onToggleVideo={toggleVideo}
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
                <p>If this user violated our community guidelines, please report them.</p>
                <div className="report-options">
                    <button className="btn btn-secondary w-full" onClick={() => setShowReportModal(false)}>
                        Harassment
                    </button>
                    <button className="btn btn-secondary w-full" onClick={() => setShowReportModal(false)}>
                        Inappropriate Content
                    </button>
                    <button className="btn btn-secondary w-full" onClick={() => setShowReportModal(false)}>
                        Other
                    </button>
                </div>
                <button
                    className="btn btn-ghost w-full mt-4"
                    onClick={() => setShowReportModal(false)}
                >
                    Cancel
                </button>
            </Modal>
        </div>
    );
}

export default VideoRoom;
