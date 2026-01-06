/**
 * Text Room page - Text-only chat experience.
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSession } from '../context/SessionContext';
import { useMatchmaking } from '../hooks/useMatchmaking';
import { useWebSocket } from '../hooks/useWebSocket';
import { WS_ENDPOINTS } from '../utils/constants';
import { formatTime, getAvatarGradient } from '../utils/helpers';
import Modal from '../components/common/Modal';
import Spinner from '../components/common/Spinner';
import './TextRoom.css';

function TextRoom() {
    const navigate = useNavigate();
    const { sessionId } = useSession();
    const messagesEndRef = useRef(null);
    const inputRef = useRef(null);

    const [messages, setMessages] = useState([]);
    const [inputValue, setInputValue] = useState('');
    const [isTyping, setIsTyping] = useState(false);
    const [partnerTyping, setPartnerTyping] = useState(false);
    const [showReportModal, setShowReportModal] = useState(false);

    // Matchmaking hook
    const {
        isConnected: isMatchmakingConnected,
        roomId,
        isSearching,
        isMatched,
        partnerDisconnected,
        startSearching,
        skip,
        fullDisconnect,
    } = useMatchmaking();

    // Chat WebSocket
    const chatUrl = roomId && sessionId
        ? `${WS_ENDPOINTS.CHAT(roomId)}?session_id=${sessionId}`
        : null;

    const {
        isConnected: isChatConnected,
        send: sendChat,
        subscribe: subscribeChat,
    } = useWebSocket(chatUrl, { reconnect: false });

    // Start searching on mount
    useEffect(() => {
        if (isMatchmakingConnected && !isSearching && !isMatched) {
            startSearching('text');
        }

        return () => {
            fullDisconnect();
        };
    }, [isMatchmakingConnected]);

    // Subscribe to chat events
    useEffect(() => {
        if (!isChatConnected) return;

        const unsubMessage = subscribeChat('message', (data) => {
            setMessages(prev => [...prev, {
                id: Date.now(),
                content: data.content,
                isOwn: data.is_own,
                timestamp: data.timestamp,
            }]);
        });

        const unsubSystem = subscribeChat('system', (data) => {
            setMessages(prev => [...prev, {
                id: Date.now(),
                content: data.message,
                isSystem: true,
                timestamp: data.timestamp,
            }]);
        });

        const unsubTyping = subscribeChat('typing', (data) => {
            setPartnerTyping(data.is_typing);
        });

        return () => {
            unsubMessage?.();
            unsubSystem?.();
            unsubTyping?.();
        };
    }, [isChatConnected, subscribeChat]);

    // Clear messages on partner disconnect
    useEffect(() => {
        if (partnerDisconnected) {
            setMessages([{
                id: Date.now(),
                content: 'Your partner has disconnected. Finding a new partner...',
                isSystem: true,
                timestamp: new Date().toISOString(),
            }]);
            setPartnerTyping(false);
        }
    }, [partnerDisconnected]);

    // Clear messages on new match
    useEffect(() => {
        if (isMatched && isChatConnected) {
            setMessages([{
                id: Date.now(),
                content: 'You are now connected with a stranger. Say hi!',
                isSystem: true,
                timestamp: new Date().toISOString(),
            }]);
        }
    }, [isMatched, isChatConnected]);

    // Scroll to bottom on new messages
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    // Focus input when matched
    useEffect(() => {
        if (isMatched && isChatConnected) {
            inputRef.current?.focus();
        }
    }, [isMatched, isChatConnected]);

    // Handle typing indicator
    useEffect(() => {
        let timeout;

        if (isTyping) {
            sendChat('typing');
            timeout = setTimeout(() => {
                setIsTyping(false);
                sendChat('stop_typing');
            }, 2000);
        }

        return () => clearTimeout(timeout);
    }, [isTyping, sendChat]);

    const handleSendMessage = useCallback((e) => {
        e.preventDefault();

        const content = inputValue.trim();
        if (!content || !isChatConnected) return;

        sendChat('message', { content });
        setInputValue('');
        setIsTyping(false);
        sendChat('stop_typing');
    }, [inputValue, isChatConnected, sendChat]);

    const handleInputChange = (e) => {
        setInputValue(e.target.value);
        if (!isTyping) {
            setIsTyping(true);
        }
    };

    const handleSkip = useCallback(() => {
        setMessages([]);
        skip();
    }, [skip]);

    const handleDisconnect = useCallback(() => {
        fullDisconnect();
        navigate('/');
    }, [fullDisconnect, navigate]);

    return (
        <div className="text-room">
            {/* Header */}
            <header className="text-header">
                <button className="back-btn" onClick={handleDisconnect}>
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <line x1="19" y1="12" x2="5" y2="12" />
                        <polyline points="12 19 5 12 12 5" />
                    </svg>
                </button>

                <div className="header-info">
                    {isMatched ? (
                        <>
                            <div
                                className="partner-indicator"
                                style={{ background: getAvatarGradient(roomId || 'default') }}
                            />
                            <span>Stranger</span>
                        </>
                    ) : (
                        <span className="text-muted">Finding someone...</span>
                    )}
                </div>

                <div className="header-actions">
                    <button
                        className="skip-btn-small"
                        onClick={handleSkip}
                        disabled={!isMatched}
                        title="Find new partner"
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <polygon points="5 4 15 12 5 20 5 4" />
                            <line x1="19" y1="5" x2="19" y2="19" />
                        </svg>
                    </button>

                    <button
                        className="report-btn-small"
                        onClick={() => setShowReportModal(true)}
                        disabled={!isMatched}
                        title="Report user"
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z" />
                            <line x1="4" y1="22" x2="4" y2="15" />
                        </svg>
                    </button>
                </div>
            </header>

            {/* Messages */}
            <div className="messages-container">
                {isSearching ? (
                    <div className="searching-overlay">
                        <Spinner size="lg" />
                        <h3>Looking for someone to chat with...</h3>
                    </div>
                ) : (
                    <div className="messages-list">
                        {messages.map((msg) => (
                            <div
                                key={msg.id}
                                className={`chat-message ${msg.isSystem ? 'system' : msg.isOwn ? 'own' : 'other'}`}
                            >
                                {msg.content}
                                {!msg.isSystem && (
                                    <span className="message-time">{formatTime(msg.timestamp)}</span>
                                )}
                            </div>
                        ))}

                        {partnerTyping && (
                            <div className="typing-indicator">
                                <span></span>
                                <span></span>
                                <span></span>
                            </div>
                        )}

                        <div ref={messagesEndRef} />
                    </div>
                )}
            </div>

            {/* Input */}
            <form className="message-input-form" onSubmit={handleSendMessage}>
                <input
                    ref={inputRef}
                    type="text"
                    className="message-input"
                    placeholder={isMatched ? "Type a message..." : "Waiting for partner..."}
                    value={inputValue}
                    onChange={handleInputChange}
                    disabled={!isMatched || !isChatConnected}
                    maxLength={1000}
                />
                <button
                    type="submit"
                    className="send-btn"
                    disabled={!inputValue.trim() || !isMatched}
                >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <line x1="22" y1="2" x2="11" y2="13" />
                        <polygon points="22 2 15 22 11 13 2 9 22 2" />
                    </svg>
                </button>
            </form>

            {/* Report Modal */}
            <Modal
                isOpen={showReportModal}
                onClose={() => setShowReportModal(false)}
                title="Report User"
            >
                <p>Report this user for inappropriate behavior.</p>
                <div className="report-options">
                    <button className="btn btn-secondary w-full">Harassment</button>
                    <button className="btn btn-secondary w-full">Spam</button>
                    <button className="btn btn-secondary w-full">Inappropriate Content</button>
                </div>
                <button className="btn btn-ghost w-full mt-4" onClick={() => setShowReportModal(false)}>
                    Cancel
                </button>
            </Modal>
        </div>
    );
}

export default TextRoom;
