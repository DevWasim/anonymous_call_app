/**
 * Advanced Admin Dashboard - Overview page with real-time stats
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { Link } from 'react-router-dom';
import { useAdmin } from '../../context/AdminContext';
import './AdminDashboard.css';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000';
const ADMIN_PATH = import.meta.env.VITE_ADMIN_PATH || 'secure-admin-panel';

function AdminOverview() {
    const { isAuthenticated, logout } = useAdmin();
    const wsRef = useRef(null);

    // Live stats
    const [stats, setStats] = useState({
        online_total: 0,
        online_video: 0,
        online_audio: 0,
        online_text: 0,
        rooms_active: 0,
        queue_video: 0,
        queue_audio: 0,
        queue_text: 0,
        matches_today: 0,
        skips_today: 0,
        errors_today: 0,
    });

    // Quick stats
    const [reportStats, setReportStats] = useState({ pending: 0, total: 0 });
    const [banStats, setBanStats] = useState({ active: 0, total: 0 });
    const [systemHealth, setSystemHealth] = useState({ redis: 'unknown', database: 'unknown' });

    // ─────────────────────────────────────────────────────────────
    // WebSocket for Live Stats
    // ─────────────────────────────────────────────────────────────

    const connectWebSocket = useCallback(() => {
        if (wsRef.current?.readyState === WebSocket.OPEN) return;

        const ws = new WebSocket(`${WS_URL}/ws/admin/dashboard/`);
        wsRef.current = ws;

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'stats_update') {
                setStats(data.data);
            }
        };

        ws.onerror = () => {
            console.error('Admin WebSocket error');
        };

        ws.onclose = () => {
            // Reconnect after 5 seconds
            setTimeout(connectWebSocket, 5000);
        };
    }, []);

    useEffect(() => {
        if (isAuthenticated) {
            connectWebSocket();
            fetchQuickStats();
        }

        return () => {
            if (wsRef.current) {
                wsRef.current.close();
            }
        };
    }, [isAuthenticated, connectWebSocket]);

    // ─────────────────────────────────────────────────────────────
    // Fetch Quick Stats
    // ─────────────────────────────────────────────────────────────

    const fetchQuickStats = async () => {
        try {
            const [reportsRes, bansRes, healthRes] = await Promise.all([
                fetch(`${API_BASE}/${ADMIN_PATH}/api/v2/reports/stats/`, { credentials: 'include' }),
                fetch(`${API_BASE}/${ADMIN_PATH}/api/v2/bans/stats/`, { credentials: 'include' }),
                fetch(`${API_BASE}/${ADMIN_PATH}/api/v2/system/health/`, { credentials: 'include' }),
            ]);

            if (reportsRes.ok) {
                const data = await reportsRes.json();
                setReportStats(data);
            }

            if (bansRes.ok) {
                const data = await bansRes.json();
                setBanStats(data);
            }

            if (healthRes.ok) {
                const data = await healthRes.json();
                setSystemHealth({
                    redis: data.redis?.status || 'unknown',
                    database: data.database?.status || 'unknown',
                });
            }
        } catch (err) {
            console.error('Failed to fetch quick stats:', err);
        }
    };

    // Refresh stats periodically
    useEffect(() => {
        const interval = setInterval(fetchQuickStats, 30000);
        return () => clearInterval(interval);
    }, []);

    // ─────────────────────────────────────────────────────────────
    // Render
    // ─────────────────────────────────────────────────────────────

    return (
        <div className="admin-dashboard">
            {/* Sidebar */}
            <aside className="admin-sidebar">
                <div className="sidebar-header">
                    <h2>Admin Panel</h2>
                </div>

                <nav className="sidebar-nav">
                    <Link to={`/${ADMIN_PATH}/overview`} className="nav-item active">
                        <span className="nav-icon">📊</span>
                        Overview
                    </Link>
                    <Link to={`/${ADMIN_PATH}/sessions`} className="nav-item">
                        <span className="nav-icon">👥</span>
                        Sessions
                    </Link>
                    <Link to={`/${ADMIN_PATH}/reports`} className="nav-item">
                        <span className="nav-icon">🚨</span>
                        Reports
                        {reportStats.pending > 0 && (
                            <span className="nav-badge">{reportStats.pending}</span>
                        )}
                    </Link>
                    <Link to={`/${ADMIN_PATH}/bans`} className="nav-item">
                        <span className="nav-icon">🚫</span>
                        Bans
                    </Link>
                    <Link to={`/${ADMIN_PATH}/analytics`} className="nav-item">
                        <span className="nav-icon">📈</span>
                        Analytics
                    </Link>
                    <Link to={`/${ADMIN_PATH}/audit`} className="nav-item">
                        <span className="nav-icon">📋</span>
                        Audit Logs
                    </Link>
                    <Link to={`/${ADMIN_PATH}/system`} className="nav-item">
                        <span className="nav-icon">⚙️</span>
                        System
                    </Link>
                </nav>

                <div className="sidebar-footer">
                    <button onClick={logout} className="logout-btn">
                        Logout
                    </button>
                </div>
            </aside>

            {/* Main Content */}
            <main className="admin-main">
                <header className="admin-header">
                    <h1>Dashboard Overview</h1>
                    <div className="header-status">
                        <span className={`status-dot ${systemHealth.redis === 'healthy' ? 'green' : 'red'}`}></span>
                        Redis
                        <span className={`status-dot ${systemHealth.database === 'healthy' ? 'green' : 'red'}`}></span>
                        Database
                    </div>
                </header>

                {/* Live Stats Grid */}
                <section className="stats-section">
                    <h2>Live Statistics</h2>
                    <div className="stats-grid">
                        <div className="stat-card primary">
                            <div className="stat-value">{stats.online_total}</div>
                            <div className="stat-label">Online Users</div>
                        </div>
                        <div className="stat-card">
                            <div className="stat-value">{stats.online_video}</div>
                            <div className="stat-label">Video Users</div>
                        </div>
                        <div className="stat-card">
                            <div className="stat-value">{stats.online_audio}</div>
                            <div className="stat-label">Audio Users</div>
                        </div>
                        <div className="stat-card">
                            <div className="stat-value">{stats.online_text}</div>
                            <div className="stat-label">Text Users</div>
                        </div>
                        <div className="stat-card">
                            <div className="stat-value">{stats.rooms_active}</div>
                            <div className="stat-label">Active Rooms</div>
                        </div>
                        <div className="stat-card">
                            <div className="stat-value">{stats.queue_video + stats.queue_audio + stats.queue_text}</div>
                            <div className="stat-label">In Queue</div>
                        </div>
                    </div>
                </section>

                {/* Today's Activity */}
                <section className="stats-section">
                    <h2>Today's Activity</h2>
                    <div className="stats-grid">
                        <div className="stat-card success">
                            <div className="stat-value">{stats.matches_today}</div>
                            <div className="stat-label">Matches</div>
                        </div>
                        <div className="stat-card warning">
                            <div className="stat-value">{stats.skips_today}</div>
                            <div className="stat-label">Skips</div>
                        </div>
                        <div className="stat-card danger">
                            <div className="stat-value">{stats.errors_today}</div>
                            <div className="stat-label">Errors</div>
                        </div>
                    </div>
                </section>

                {/* Quick Actions */}
                <section className="stats-section">
                    <h2>Quick Overview</h2>
                    <div className="quick-cards">
                        <Link to={`/${ADMIN_PATH}/reports`} className="quick-card">
                            <div className="quick-icon">🚨</div>
                            <div className="quick-content">
                                <div className="quick-value">{reportStats.pending}</div>
                                <div className="quick-label">Pending Reports</div>
                            </div>
                        </Link>
                        <Link to={`/${ADMIN_PATH}/bans`} className="quick-card">
                            <div className="quick-icon">🚫</div>
                            <div className="quick-content">
                                <div className="quick-value">{banStats.active}</div>
                                <div className="quick-label">Active Bans</div>
                            </div>
                        </Link>
                        <Link to={`/${ADMIN_PATH}/sessions`} className="quick-card">
                            <div className="quick-icon">👥</div>
                            <div className="quick-content">
                                <div className="quick-value">{stats.online_total}</div>
                                <div className="quick-label">Active Sessions</div>
                            </div>
                        </Link>
                    </div>
                </section>
            </main>
        </div>
    );
}

export default AdminOverview;
