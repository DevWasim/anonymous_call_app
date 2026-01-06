/**
 * Admin System Health page - Monitor infrastructure status
 */

import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useAdmin } from '../../context/AdminContext';
import './AdminDashboard.css';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const ADMIN_PATH = import.meta.env.VITE_ADMIN_PATH || 'secure-admin-panel';

function AdminSystem() {
    const { isAuthenticated } = useAdmin();
    const [health, setHealth] = useState(null);
    const [loading, setLoading] = useState(true);

    const fetchHealth = useCallback(async () => {
        setLoading(true);
        try {
            const res = await fetch(`${API_BASE}/${ADMIN_PATH}/api/v2/system/health/`, {
                credentials: 'include',
            });

            if (res.ok) setHealth(await res.json());
        } catch (err) {
            console.error('Failed to fetch health:', err);
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        if (isAuthenticated) {
            fetchHealth();
            const interval = setInterval(fetchHealth, 15000);
            return () => clearInterval(interval);
        }
    }, [isAuthenticated, fetchHealth]);

    const StatusCard = ({ title, status, details }) => (
        <div className={`stat-card ${status === 'healthy' ? 'success' : 'danger'}`}>
            <div className="stat-value" style={{ fontSize: '1.5rem' }}>
                {status === 'healthy' ? '✓' : '✗'}
            </div>
            <div className="stat-label">{title}</div>
            {details && <div style={{ fontSize: '0.75rem', color: '#94a3b8', marginTop: '0.5rem' }}>{details}</div>}
        </div>
    );

    return (
        <div className="admin-dashboard">
            <aside className="admin-sidebar">
                <div className="sidebar-header"><h2>Admin Panel</h2></div>
                <nav className="sidebar-nav">
                    <Link to={`/${ADMIN_PATH}/overview`} className="nav-item"><span className="nav-icon">📊</span> Overview</Link>
                    <Link to={`/${ADMIN_PATH}/sessions`} className="nav-item"><span className="nav-icon">👥</span> Sessions</Link>
                    <Link to={`/${ADMIN_PATH}/reports`} className="nav-item"><span className="nav-icon">🚨</span> Reports</Link>
                    <Link to={`/${ADMIN_PATH}/bans`} className="nav-item"><span className="nav-icon">🚫</span> Bans</Link>
                    <Link to={`/${ADMIN_PATH}/analytics`} className="nav-item"><span className="nav-icon">📈</span> Analytics</Link>
                    <Link to={`/${ADMIN_PATH}/audit`} className="nav-item"><span className="nav-icon">📋</span> Audit Logs</Link>
                    <Link to={`/${ADMIN_PATH}/system`} className="nav-item active"><span className="nav-icon">⚙️</span> System</Link>
                </nav>
            </aside>

            <main className="admin-main">
                <header className="admin-header">
                    <h1>System Health</h1>
                    <button onClick={fetchHealth} className="action-btn action-btn-primary">Refresh</button>
                </header>

                {loading && !health ? (
                    <p style={{ color: '#64748b' }}>Loading...</p>
                ) : health ? (
                    <>
                        <section className="stats-section">
                            <h2>Infrastructure Status</h2>
                            <div className="stats-grid">
                                <StatusCard
                                    title="Redis"
                                    status={health.redis?.status}
                                    details={health.redis?.latency_ms ? `${health.redis.latency_ms}ms latency` : health.redis?.error}
                                />
                                <StatusCard
                                    title="Database"
                                    status={health.database?.status}
                                    details={health.database?.error}
                                />
                                <StatusCard
                                    title="Channels"
                                    status={health.channels?.status}
                                    details={health.channels?.backend}
                                />
                            </div>
                        </section>

                        {health.redis?.status === 'healthy' && (
                            <section className="stats-section">
                                <h2>Redis Info</h2>
                                <div className="admin-table-container">
                                    <table className="admin-table">
                                        <tbody>
                                            <tr>
                                                <td>Memory Used</td>
                                                <td>{health.redis?.used_memory || 'N/A'}</td>
                                            </tr>
                                            <tr>
                                                <td>Latency</td>
                                                <td>{health.redis?.latency_ms || 0} ms</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            </section>
                        )}

                        <section className="stats-section">
                            <h2>Last Updated</h2>
                            <p style={{ color: '#94a3b8' }}>{new Date(health.timestamp).toLocaleString()}</p>
                        </section>
                    </>
                ) : (
                    <p style={{ color: '#ef4444' }}>Failed to load health status</p>
                )}
            </main>
        </div>
    );
}

export default AdminSystem;
