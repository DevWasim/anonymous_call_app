/**
 * Home page - Landing page with mode selection.
 */

import { useNavigate } from 'react-router-dom';
import './Home.css';

function Home() {
    const navigate = useNavigate();

    return (
        <div className="home-page">
            {/* Hero Section */}
            <header className="hero">
                <div className="hero-content">
                    <div className="logo">
                        <div className="logo-icon">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                            </svg>
                        </div>
                        <span className="logo-text">AnonChat</span>
                    </div>

                    <h1 className="hero-title">
                        Connect <span className="text-gradient">Anonymously</span>
                    </h1>

                    <p className="hero-subtitle">
                        Meet new people through random video, audio, and text chats.
                        No accounts. No logs. Complete privacy.
                    </p>

                    <div className="mode-cards">
                        {/* Video Chat */}
                        <button
                            className="mode-card card-hover"
                            onClick={() => navigate('/video')}
                        >
                            <div className="mode-icon video-icon">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <polygon points="23 7 16 12 23 17 23 7" />
                                    <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
                                </svg>
                            </div>
                            <h3 className="mode-title">Video Chat</h3>
                            <p className="mode-description">
                                Face-to-face conversations with random people
                            </p>
                            <span className="mode-cta">Start Video →</span>
                        </button>

                        {/* Audio Chat */}
                        <button
                            className="mode-card card-hover"
                            onClick={() => navigate('/audio')}
                        >
                            <div className="mode-icon audio-icon">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
                                    <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                                    <line x1="12" y1="19" x2="12" y2="23" />
                                    <line x1="8" y1="23" x2="16" y2="23" />
                                </svg>
                            </div>
                            <h3 className="mode-title">Audio Chat</h3>
                            <p className="mode-description">
                                Voice-only conversations for deeper connection
                            </p>
                            <span className="mode-cta">Start Audio →</span>
                        </button>

                        {/* Text Chat */}
                        <button
                            className="mode-card card-hover"
                            onClick={() => navigate('/text')}
                        >
                            <div className="mode-icon text-icon">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
                                </svg>
                            </div>
                            <h3 className="mode-title">Text Chat</h3>
                            <p className="mode-description">
                                Quick text conversations with strangers
                            </p>
                            <span className="mode-cta">Start Texting →</span>
                        </button>
                    </div>
                </div>
            </header>

            {/* Features Section */}
            <section className="features">
                <div className="container">
                    <div className="features-grid">
                        <div className="feature">
                            <div className="feature-icon">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                                    <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                                </svg>
                            </div>
                            <h4>100% Anonymous</h4>
                            <p>No accounts, no personal data collected</p>
                        </div>

                        <div className="feature">
                            <div className="feature-icon">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                                </svg>
                            </div>
                            <h4>Secure & Private</h4>
                            <p>Peer-to-peer connections, no data stored</p>
                        </div>

                        <div className="feature">
                            <div className="feature-icon">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <circle cx="12" cy="12" r="10" />
                                    <polyline points="12 6 12 12 16 14" />
                                </svg>
                            </div>
                            <h4>Instant Matching</h4>
                            <p>Connect with someone new in seconds</p>
                        </div>

                        <div className="feature">
                            <div className="feature-icon">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
                                    <circle cx="9" cy="7" r="4" />
                                    <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
                                    <path d="M16 3.13a4 4 0 0 1 0 7.75" />
                                </svg>
                            </div>
                            <h4>Random Matching</h4>
                            <p>Meet people from around the world</p>
                        </div>
                    </div>
                </div>
            </section>

            {/* Footer */}
            <footer className="footer">
                <div className="container">
                    <p className="footer-text">
                        By using AnonChat, you agree to our community guidelines.
                        Be respectful, stay safe, and have fun!
                    </p>
                    <p className="footer-copyright">
                        © 2024 AnonChat. All rights reserved.
                    </p>
                </div>
            </footer>
        </div>
    );
}

export default Home;
