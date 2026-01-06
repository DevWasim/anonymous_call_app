/**
 * VideoCall page - Random one-to-one video chat with text chat panel.
 * Horizontal layout: Video (left) | Chat (right)
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { getSessionId } from '../utils/helpers';
import './VideoCall.css';

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000';

// WebRTC config
const RTC_CONFIG = {
    iceServers: [
        { urls: 'stun:stun.l.google.com:19302' },
        { urls: 'stun:stun1.l.google.com:19302' },
    ],
    iceCandidatePoolSize: 10,
};

function VideoCall() {
    const navigate = useNavigate();
    const sessionId = getSessionId();

    // Refs
    const localVideoRef = useRef(null);
    const remoteVideoRef = useRef(null);
    const wsRef = useRef(null);
    const pcRef = useRef(null);
    const localStreamRef = useRef(null);
    const chatContainerRef = useRef(null);

    // Connection state
    const [status, setStatus] = useState('idle'); // idle, connecting, searching, matched, connected
    const [isInitiator, setIsInitiator] = useState(false);
    const [roomId, setRoomId] = useState(null);

    // Media state
    const [cameraOn, setCameraOn] = useState(true);
    const [micOn, setMicOn] = useState(true);
    const [peerCameraOn, setPeerCameraOn] = useState(true);
    const [peerMicOn, setPeerMicOn] = useState(true);

    // Chat state
    const [messages, setMessages] = useState([]);
    const [inputMessage, setInputMessage] = useState('');
    const [peerTyping, setPeerTyping] = useState(false);

    // Error state
    const [error, setError] = useState(null);

    // ─────────────────────────────────────────────────────────────
    // WebSocket Connection
    // ─────────────────────────────────────────────────────────────

    const connectWebSocket = useCallback(() => {
        if (wsRef.current?.readyState === WebSocket.OPEN) return;

        const ws = new WebSocket(`${WS_URL}/ws/videocall/?session_id=${sessionId}`);
        wsRef.current = ws;

        ws.onopen = () => {
            setStatus('connecting');
            setError(null);
        };

        ws.onclose = () => {
            setStatus('idle');
            cleanup();
        };

        ws.onerror = () => {
            setError('Connection failed');
            setStatus('idle');
        };

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            handleWebSocketMessage(data);
        };
    }, [sessionId]);

    const sendMessage = useCallback((type, payload = {}) => {
        if (wsRef.current?.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify({ type, ...payload }));
        }
    }, []);

    // ─────────────────────────────────────────────────────────────
    // WebSocket Message Handler
    // ─────────────────────────────────────────────────────────────

    const handleWebSocketMessage = useCallback(async (data) => {
        switch (data.type) {
            case 'connected':
                setStatus('connected');
                break;

            case 'searching':
                setStatus('searching');
                setMessages([]);
                break;

            case 'queued':
                setStatus('searching');
                break;

            case 'matched':
                setStatus('matched');
                setRoomId(data.room_id);
                setIsInitiator(data.is_initiator);
                setPeerCameraOn(true);
                setPeerMicOn(true);
                setMessages([{ id: Date.now(), type: 'system', text: 'Connected with a stranger!' }]);

                // Initiator creates offer
                if (data.is_initiator) {
                    await createOffer();
                }
                break;

            case 'webrtc_offer':
                await handleOffer(data.sdp);
                break;

            case 'webrtc_answer':
                await handleAnswer(data.sdp);
                break;

            case 'webrtc_ice_candidate':
                await handleIceCandidate(data.candidate);
                break;

            case 'peer_camera_toggle':
                setPeerCameraOn(data.enabled);
                break;

            case 'peer_mic_toggle':
                setPeerMicOn(data.enabled);
                break;

            case 'chat_message':
                setMessages(prev => [...prev, {
                    id: Date.now(),
                    type: 'peer',
                    text: data.message
                }]);
                setPeerTyping(false);
                break;

            case 'chat_typing':
                setPeerTyping(data.is_typing);
                break;

            case 'peer_disconnected':
            case 'peer_skipped':
                setMessages(prev => [...prev, {
                    id: Date.now(),
                    type: 'system',
                    text: 'Stranger disconnected'
                }]);
                closePeerConnection();
                setStatus('searching');
                break;

            case 'error':
                setError(data.message);
                break;
        }
    }, []);

    // ─────────────────────────────────────────────────────────────
    // WebRTC Setup
    // ─────────────────────────────────────────────────────────────

    const getLocalStream = async () => {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' },
                audio: { echoCancellation: true, noiseSuppression: true }
            });

            localStreamRef.current = stream;
            if (localVideoRef.current) {
                localVideoRef.current.srcObject = stream;
            }

            return stream;
        } catch (err) {
            setError('Camera/microphone access required');
            throw err;
        }
    };

    const createPeerConnection = () => {
        if (pcRef.current) {
            pcRef.current.close();
        }

        const pc = new RTCPeerConnection(RTC_CONFIG);
        pcRef.current = pc;

        // Add local tracks
        if (localStreamRef.current) {
            localStreamRef.current.getTracks().forEach(track => {
                pc.addTrack(track, localStreamRef.current);
            });
        }

        // Handle remote stream
        pc.ontrack = (event) => {
            if (remoteVideoRef.current && event.streams[0]) {
                remoteVideoRef.current.srcObject = event.streams[0];
            }
        };

        // Handle ICE candidates
        pc.onicecandidate = (event) => {
            if (event.candidate) {
                sendMessage('webrtc_ice_candidate', {
                    candidate: {
                        candidate: event.candidate.candidate,
                        sdpMid: event.candidate.sdpMid,
                        sdpMLineIndex: event.candidate.sdpMLineIndex
                    }
                });
            }
        };

        // Connection state
        pc.onconnectionstatechange = () => {
            if (pc.connectionState === 'connected') {
                setStatus('connected');
            } else if (pc.connectionState === 'failed' || pc.connectionState === 'disconnected') {
                closePeerConnection();
            }
        };

        return pc;
    };

    const createOffer = async () => {
        const pc = createPeerConnection();

        const offer = await pc.createOffer({
            offerToReceiveAudio: true,
            offerToReceiveVideo: true
        });

        await pc.setLocalDescription(offer);

        sendMessage('webrtc_offer', { sdp: offer.sdp });
    };

    const handleOffer = async (sdp) => {
        const pc = createPeerConnection();

        await pc.setRemoteDescription(new RTCSessionDescription({ type: 'offer', sdp }));

        const answer = await pc.createAnswer();
        await pc.setLocalDescription(answer);

        sendMessage('webrtc_answer', { sdp: answer.sdp });
    };

    const handleAnswer = async (sdp) => {
        if (pcRef.current) {
            await pcRef.current.setRemoteDescription(
                new RTCSessionDescription({ type: 'answer', sdp })
            );
        }
    };

    const handleIceCandidate = async (candidate) => {
        if (pcRef.current && candidate) {
            try {
                await pcRef.current.addIceCandidate(new RTCIceCandidate(candidate));
            } catch (err) {
                // Ignore errors for candidates arriving before remote description
            }
        }
    };

    const closePeerConnection = () => {
        if (pcRef.current) {
            pcRef.current.close();
            pcRef.current = null;
        }

        if (remoteVideoRef.current) {
            remoteVideoRef.current.srcObject = null;
        }

        setRoomId(null);
        setPeerCameraOn(true);
        setPeerMicOn(true);
        setPeerTyping(false);
    };

    // ─────────────────────────────────────────────────────────────
    // Media Controls
    // ─────────────────────────────────────────────────────────────

    const toggleCamera = () => {
        if (localStreamRef.current) {
            const videoTrack = localStreamRef.current.getVideoTracks()[0];
            if (videoTrack) {
                const newState = !cameraOn;
                videoTrack.enabled = newState;
                setCameraOn(newState);
                sendMessage('toggle_camera', { enabled: newState });
            }
        }
    };

    const toggleMic = () => {
        if (localStreamRef.current) {
            const audioTrack = localStreamRef.current.getAudioTracks()[0];
            if (audioTrack) {
                const newState = !micOn;
                audioTrack.enabled = newState;
                setMicOn(newState);
                sendMessage('toggle_mic', { enabled: newState });
            }
        }
    };

    // ─────────────────────────────────────────────────────────────
    // Call Controls
    // ─────────────────────────────────────────────────────────────

    const startCall = async () => {
        try {
            await getLocalStream();
            connectWebSocket();

            // Wait for connection then join queue
            setTimeout(() => {
                sendMessage('join_queue');
            }, 500);
        } catch (err) {
            setError('Failed to start call');
        }
    };

    const handleNext = () => {
        closePeerConnection();
        setMessages([]);
        sendMessage('next');
    };

    const handleDisconnect = () => {
        sendMessage('disconnect_call');
        cleanup();
        navigate('/');
    };

    const cleanup = () => {
        closePeerConnection();

        if (localStreamRef.current) {
            localStreamRef.current.getTracks().forEach(track => track.stop());
            localStreamRef.current = null;
        }

        if (wsRef.current) {
            wsRef.current.close();
            wsRef.current = null;
        }

        setMessages([]);
    };

    // ─────────────────────────────────────────────────────────────
    // Chat
    // ─────────────────────────────────────────────────────────────

    const handleSendChat = (e) => {
        e.preventDefault();
        const text = inputMessage.trim();
        if (!text) return;

        sendMessage('chat_message', { message: text });
        setMessages(prev => [...prev, { id: Date.now(), type: 'self', text }]);
        setInputMessage('');
        sendMessage('typing', { is_typing: false });
    };

    const handleInputChange = (e) => {
        setInputMessage(e.target.value);
        sendMessage('typing', { is_typing: e.target.value.length > 0 });
    };

    // Auto-scroll chat
    useEffect(() => {
        if (chatContainerRef.current) {
            chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
        }
    }, [messages]);

    // Cleanup on unmount
    useEffect(() => {
        return () => cleanup();
    }, []);

    // ─────────────────────────────────────────────────────────────
    // Render
    // ─────────────────────────────────────────────────────────────

    const isInCall = status === 'matched' || status === 'connected';
    const isSearching = status === 'searching';

    return (
        <div className="videocall-page">
            {/* Start Screen */}
            {status === 'idle' && (
                <div className="start-screen">
                    <div className="start-content">
                        <h1>Random Video Chat</h1>
                        <p>Connect with strangers through video</p>

                        {error && <div className="error-banner">{error}</div>}

                        <button className="start-btn" onClick={startCall}>
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <polygon points="23 7 16 12 23 17 23 7" />
                                <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
                            </svg>
                            Start Video Chat
                        </button>

                        <button className="back-btn" onClick={() => navigate('/')}>
                            ← Back to Home
                        </button>
                    </div>
                </div>
            )}

            {/* Main Call Interface */}
            {status !== 'idle' && (
                <div className="call-interface">
                    {/* Video Column (Left) */}
                    <div className="video-column">
                        {/* Remote Video */}
                        <div className="remote-video-container">
                            <video
                                ref={remoteVideoRef}
                                autoPlay
                                playsInline
                                className={!peerCameraOn ? 'video-hidden' : ''}
                            />

                            {/* Searching Overlay */}
                            {isSearching && (
                                <div className="video-overlay">
                                    <div className="searching-spinner"></div>
                                    <span>Looking for someone...</span>
                                </div>
                            )}

                            {/* Peer Camera Off */}
                            {isInCall && !peerCameraOn && (
                                <div className="video-overlay">
                                    <div className="camera-off-icon">
                                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                            <path d="M16 16v1a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2" />
                                            <line x1="1" y1="1" x2="23" y2="23" />
                                        </svg>
                                    </div>
                                    <span>Camera off</span>
                                </div>
                            )}

                            {/* Peer Mic Indicator */}
                            {isInCall && !peerMicOn && (
                                <div className="mic-indicator muted">
                                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                        <line x1="1" y1="1" x2="23" y2="23" />
                                        <path d="M9 9v3a3 3 0 0 0 5.12 2.12" />
                                    </svg>
                                </div>
                            )}
                        </div>

                        {/* Local Video (PiP) */}
                        <div className={`local-video-container ${!cameraOn ? 'camera-off' : ''}`}>
                            <video
                                ref={localVideoRef}
                                autoPlay
                                playsInline
                                muted
                            />
                            {!cameraOn && (
                                <div className="local-camera-off">
                                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                        <path d="M16 16v1a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2" />
                                        <line x1="1" y1="1" x2="23" y2="23" />
                                    </svg>
                                </div>
                            )}
                        </div>

                        {/* Controls */}
                        <div className="video-controls">
                            <button
                                className={`control-btn ${micOn ? '' : 'off'}`}
                                onClick={toggleMic}
                                title={micOn ? 'Mute' : 'Unmute'}
                            >
                                {micOn ? (
                                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                        <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
                                        <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                                        <line x1="12" y1="19" x2="12" y2="23" />
                                        <line x1="8" y1="23" x2="16" y2="23" />
                                    </svg>
                                ) : (
                                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                        <line x1="1" y1="1" x2="23" y2="23" />
                                        <path d="M9 9v3a3 3 0 0 0 5.12 2.12M15 9.34V4a3 3 0 0 0-5.94-.6" />
                                        <path d="M17 16.95A7 7 0 0 1 5 12v-2m14 0v2a7 7 0 0 1-.11 1.23" />
                                        <line x1="12" y1="19" x2="12" y2="23" />
                                        <line x1="8" y1="23" x2="16" y2="23" />
                                    </svg>
                                )}
                            </button>

                            <button
                                className={`control-btn ${cameraOn ? '' : 'off'}`}
                                onClick={toggleCamera}
                                title={cameraOn ? 'Turn off camera' : 'Turn on camera'}
                            >
                                {cameraOn ? (
                                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                        <polygon points="23 7 16 12 23 17 23 7" />
                                        <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
                                    </svg>
                                ) : (
                                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                        <path d="M16 16v1a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2m5.66 0H14a2 2 0 0 1 2 2v3.34" />
                                        <line x1="1" y1="1" x2="23" y2="23" />
                                        <polygon points="23 7 16 12 23 17 23 7" />
                                    </svg>
                                )}
                            </button>

                            <button
                                className="control-btn next-btn"
                                onClick={handleNext}
                                disabled={isSearching}
                                title="Next person"
                            >
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <polygon points="5 4 15 12 5 20 5 4" />
                                    <line x1="19" y1="5" x2="19" y2="19" />
                                </svg>
                                <span>Next</span>
                            </button>

                            <button
                                className="control-btn end-btn"
                                onClick={handleDisconnect}
                                title="End call"
                            >
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <path d="M10.68 13.31a16 16 0 0 0 3.41 2.6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7 2 2 0 0 1 1.72 2v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.42 19.42 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.63A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91" />
                                    <line x1="23" y1="1" x2="1" y2="23" />
                                </svg>
                            </button>
                        </div>
                    </div>

                    {/* Chat Column (Right) */}
                    <div className="chat-column">
                        <div className="chat-header">
                            <h3>Chat</h3>
                            {isInCall && <span className="status-dot connected"></span>}
                        </div>

                        <div className="chat-messages" ref={chatContainerRef}>
                            {messages.map(msg => (
                                <div key={msg.id} className={`chat-msg ${msg.type}`}>
                                    {msg.text}
                                </div>
                            ))}

                            {peerTyping && (
                                <div className="typing-indicator">
                                    <span></span><span></span><span></span>
                                </div>
                            )}
                        </div>

                        <form className="chat-input-form" onSubmit={handleSendChat}>
                            <input
                                type="text"
                                value={inputMessage}
                                onChange={handleInputChange}
                                placeholder={isInCall ? "Type a message..." : "Waiting for connection..."}
                                disabled={!isInCall}
                                maxLength={500}
                            />
                            <button type="submit" disabled={!isInCall || !inputMessage.trim()}>
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <line x1="22" y1="2" x2="11" y2="13" />
                                    <polygon points="22 2 15 22 11 13 2 9 22 2" />
                                </svg>
                            </button>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
}

export default VideoCall;
