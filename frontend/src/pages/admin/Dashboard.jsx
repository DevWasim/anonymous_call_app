/**
 * Admin Dashboard page with live stats and management.
 */

import { useState, useEffect } from 'react';
import { useAdmin } from '../../context/AdminContext';
import { useWebSocket } from '../../hooks/useWebSocket';
import { WS_ENDPOINTS, STORAGE_KEYS } from '../../utils/constants';
import api from '../../services/api';
import { formatNumber, formatDuration } from '../../utils/helpers';
import Spinner from '../../components/common/Spinner';
import './Dashboard.css';

function AdminDashboard() {
    const { admin, logout } = useAdmin();

    const [stats, setStats] = useState(null);
    const [reports, setReports] = useState([]);
    const [bans, setBans] = useState([]);
    const [activeTab, setActiveTab] = useState('overview');
    const [isLoading, setIsLoading] = useState(true);

    // Live stats WebSocket
    const adminToken = localStorage.getItem(STORAGE_KEYS.ADMIN_TOKEN);
    const statsUrl = adminToken
        ? `${WS_ENDPOINTS.ADMIN_STATS}?admin_token=${adminToken}`
        : null;

    const { subscribe: subscribeStats } = useWebSocket(statsUrl);

    // Fetch initial data
    useEffect(() => {
        const fetchData = async () => {
            try {
                const [reportsRes, bansRes] = await Promise.all([
                    api.admin.getReports({ status: 'pending' }),
                    api.admin.getBans({ is_active: true }),
                ]);

                setReports(reportsRes.results || []);
                setBans(bansRes.results || []);
            } catch (error) {
                console.error('Failed to fetch admin data:', error);
            } finally {
                setIsLoading(false);
            }
        };

        fetchData();
    }, []);

    // Subscribe to live stats
    useEffect(() => {
        if (!subscribeStats) return;

        const unsub = subscribeStats('stats_update', (data) => {
            setStats(data.data);
        });

        return () => unsub?.();
    }, [subscribeStats]);

    const handleReviewReport = async (reportId, action) => {
        try {
            if (action === 'dismiss') {
                await api.admin.dismissReport(reportId);
            } else {
                await api.admin.reviewReport(reportId);
            }

            setReports(prev => prev.filter(r => r.id !== reportId));
        } catch (error) {
            console.error('Failed to review report:', error);
        }
    };

    const handleLiftBan = async (banId) => {
        try {
            await api.admin.liftBan(banId);
            setBans(prev => prev.filter(b => b.id !== banId));
        } catch (error) {
            console.error('Failed to lift ban:', error);
        }
    };

    if (isLoading) {
        return (
            <div className="admin-loading">
                <Spinner size="xl" />
                <p>Loading dashboard...</p>
            </div>
        );
    }

    return (
        <div className="admin-dashboard">
            {/* Sidebar */}
            <aside className="admin-sidebar">
                <div className="sidebar-header">
                    <div className="admin-logo-small">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                        </svg>
                    </div>
                    <span>Admin Panel</span>
                </div>

                <nav className="sidebar-nav">
                    <button
                        className={`nav-item ${activeTab === 'overview' ? 'active' : ''}`}
                        onClick={() => setActiveTab('overview')}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <rect x="3" y="3" width="7" height="7" />
                            <rect x="14" y="3" width="7" height="7" />
                            <rect x="14" y="14" width="7" height="7" />
                            <rect x="3" y="14" width="7" height="7" />
                        </svg>
                        Overview
                    </button>

                    <button
                        className={`nav-item ${activeTab === 'reports' ? 'active' : ''}`}
                        onClick={() => setActiveTab('reports')}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z" />
                            <line x1="4" y1="22" x2="4" y2="15" />
                        </svg>
                        Reports
                        {reports.length > 0 && (
                            <span className="nav-badge">{reports.length}</span>
                        )}
                    </button>

                    <button
                        className={`nav-item ${activeTab === 'bans' ? 'active' : ''}`}
                        onClick={() => setActiveTab('bans')}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <circle cx="12" cy="12" r="10" />
                            <line x1="4.93" y1="4.93" x2="19.07" y2="19.07" />
                        </svg>
                        Bans
                    </button>
                </nav>

                <div className="sidebar-footer">
                    <div className="admin-user">
                        <div className="user-avatar">
                            {admin?.username?.charAt(0).toUpperCase()}
                        </div>
                        <div className="user-info">
                            <span className="user-name">{admin?.username}</span>
                            <span className="user-role">Administrator</span>
                        </div>
                    </div>

                    <button className="logout-btn" onClick={logout}>
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                            <polyline points="16 17 21 12 16 7" />
                            <line x1="21" y1="12" x2="9" y2="12" />
                        </svg>
                    </button>
                </div>
            </aside>

            {/* Main Content */}
            <main className="admin-main">
                <header className="main-header">
                    <h1>
                        {activeTab === 'overview' && 'Dashboard Overview'}
                        {activeTab === 'reports' && 'User Reports'}
                        {activeTab === 'bans' && 'Ban Management'}
                    </h1>

                    <div className="live-indicator">
                        <span className="pulse"></span>
                        Live
                    </div>
                </header>

                <div className="main-content">
                    {/* Overview Tab */}
                    {activeTab === 'overview' && (
                        <div className="overview-content">
                            {/* Stats Cards */}
                            <div className="stats-grid">
                                <div className="stat-card">
                                    <div className="stat-icon users">
                                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                            <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
                                            <circle cx="9" cy="7" r="4" />
                                            <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
                                            <path d="M16 3.13a4 4 0 0 1 0 7.75" />
                                        </svg>
                                    </div>
                                    <div className="stat-info">
                                        <span className="stat-value">
                                            {formatNumber(stats?.online_users || 0)}
                                        </span>
                                        <span className="stat-label">Online Users</span>
                                    </div>
                                </div>

                                <div className="stat-card">
                                    <div className="stat-icon rooms">
                                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                            <polygon points="23 7 16 12 23 17 23 7" />
                                            <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
                                        </svg>
                                    </div>
                                    <div className="stat-info">
                                        <span className="stat-value">
                                            {formatNumber(stats?.active_rooms || 0)}
                                        </span>
                                        <span className="stat-label">Active Rooms</span>
                                    </div>
                                </div>

                                <div className="stat-card">
                                    <div className="stat-icon queue">
                                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                            <circle cx="12" cy="12" r="10" />
                                            <polyline points="12 6 12 12 16 14" />
                                        </svg>
                                    </div>
                                    <div className="stat-info">
                                        <span className="stat-value">
                                            {formatNumber(
                                                (stats?.queue_sizes?.video || 0) +
                                                (stats?.queue_sizes?.audio || 0) +
                                                (stats?.queue_sizes?.text || 0)
                                            )}
                                        </span>
                                        <span className="stat-label">In Queue</span>
                                    </div>
                                </div>

                                <div className="stat-card">
                                    <div className="stat-icon reports">
                                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                            <path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z" />
                                            <line x1="4" y1="22" x2="4" y2="15" />
                                        </svg>
                                    </div>
                                    <div className="stat-info">
                                        <span className="stat-value">{reports.length}</span>
                                        <span className="stat-label">Pending Reports</span>
                                    </div>
                                </div>
                            </div>

                            {/* Queue Breakdown */}
                            <div className="card queue-breakdown">
                                <h3>Queue Breakdown</h3>
                                <div className="queue-bars">
                                    <div className="queue-item">
                                        <span className="queue-label">Video</span>
                                        <div className="queue-bar">
                                            <div
                                                className="queue-fill video"
                                                style={{ width: `${Math.min((stats?.queue_sizes?.video || 0) * 5, 100)}%` }}
                                            />
                                        </div>
                                        <span className="queue-count">{stats?.queue_sizes?.video || 0}</span>
                                    </div>

                                    <div className="queue-item">
                                        <span className="queue-label">Audio</span>
                                        <div className="queue-bar">
                                            <div
                                                className="queue-fill audio"
                                                style={{ width: `${Math.min((stats?.queue_sizes?.audio || 0) * 5, 100)}%` }}
                                            />
                                        </div>
                                        <span className="queue-count">{stats?.queue_sizes?.audio || 0}</span>
                                    </div>

                                    <div className="queue-item">
                                        <span className="queue-label">Text</span>
                                        <div className="queue-bar">
                                            <div
                                                className="queue-fill text"
                                                style={{ width: `${Math.min((stats?.queue_sizes?.text || 0) * 5, 100)}%` }}
                                            />
                                        </div>
                                        <span className="queue-count">{stats?.queue_sizes?.text || 0}</span>
                                    </div>
                                </div>
                            </div>
                        </div>
                    )}

                    {/* Reports Tab */}
                    {activeTab === 'reports' && (
                        <div className="reports-content">
                            {reports.length === 0 ? (
                                <div className="empty-state">
                                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                        <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
                                    </svg>
                                    <h3>No Pending Reports</h3>
                                    <p>All reports have been reviewed.</p>
                                </div>
                            ) : (
                                <div className="reports-list">
                                    {reports.map((report) => (
                                        <div key={report.id} className="report-card">
                                            <div className="report-header">
                                                <span className="report-reason">{report.reason}</span>
                                                <span className="report-time">
                                                    {new Date(report.created_at).toLocaleDateString()}
                                                </span>
                                            </div>

                                            {report.description && (
                                                <p className="report-description">{report.description}</p>
                                            )}

                                            <div className="report-meta">
                                                <span>Mode: {report.mode || 'N/A'}</span>
                                                <span>IP: {report.reported_ip || 'Unknown'}</span>
                                            </div>

                                            <div className="report-actions">
                                                <button
                                                    className="btn btn-sm btn-danger"
                                                    onClick={() => handleReviewReport(report.id, 'action')}
                                                >
                                                    Take Action
                                                </button>
                                                <button
                                                    className="btn btn-sm btn-ghost"
                                                    onClick={() => handleReviewReport(report.id, 'dismiss')}
                                                >
                                                    Dismiss
                                                </button>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    )}

                    {/* Bans Tab */}
                    {activeTab === 'bans' && (
                        <div className="bans-content">
                            {bans.length === 0 ? (
                                <div className="empty-state">
                                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                        <circle cx="12" cy="12" r="10" />
                                        <line x1="4.93" y1="4.93" x2="19.07" y2="19.07" />
                                    </svg>
                                    <h3>No Active Bans</h3>
                                    <p>There are no active bans at the moment.</p>
                                </div>
                            ) : (
                                <div className="bans-list">
                                    {bans.map((ban) => (
                                        <div key={ban.id} className="ban-card">
                                            <div className="ban-info">
                                                <span className="ban-type">{ban.identifier_type}</span>
                                                <span className="ban-identifier">
                                                    {ban.identifier.slice(0, 20)}...
                                                </span>
                                            </div>

                                            <p className="ban-reason">{ban.reason}</p>

                                            <div className="ban-meta">
                                                <span>Since: {new Date(ban.created_at).toLocaleDateString()}</span>
                                                {ban.expires_at && (
                                                    <span>Expires: {new Date(ban.expires_at).toLocaleDateString()}</span>
                                                )}
                                            </div>

                                            <button
                                                className="btn btn-sm btn-secondary"
                                                onClick={() => handleLiftBan(ban.id)}
                                            >
                                                Lift Ban
                                            </button>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    )}
                </div>
            </main>
        </div>
    );
}

export default AdminDashboard;
