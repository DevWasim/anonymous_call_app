/**
 * Admin Audit Logs page - View immutable action history
 */

import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useAdmin } from '../../context/AdminContext';
import './AdminDashboard.css';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const ADMIN_PATH = import.meta.env.VITE_ADMIN_PATH || 'secure-admin-panel';

function AdminAuditLogs() {
    const { isAuthenticated } = useAdmin();
    const [logs, setLogs] = useState([]);
    const [loading, setLoading] = useState(true);
    const [filter, setFilter] = useState({ action_type: '' });

    const fetchLogs = useCallback(async () => {
        setLoading(true);
        try {
            const params = new URLSearchParams();
            if (filter.action_type) params.append('action_type', filter.action_type);

            const res = await fetch(
                `${API_BASE}/${ADMIN_PATH}/api/v2/audit-logs/?${params.toString()}`,
                { credentials: 'include' }
            );

            if (res.ok) {
                const data = await res.json();
                setLogs(data.results || data);
            }
        } catch (err) {
            console.error('Failed to fetch logs:', err);
        } finally {
            setLoading(false);
        }
    }, [filter]);

    useEffect(() => {
        if (isAuthenticated) fetchLogs();
    }, [isAuthenticated, fetchLogs]);

    const getActionColor = (action) => {
        if (action.includes('ban')) return 'danger';
        if (action.includes('kick') || action.includes('kill')) return 'warning';
        if (action.includes('login')) return 'active';
        return 'pending';
    };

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
                    <Link to={`/${ADMIN_PATH}/audit`} className="nav-item active"><span className="nav-icon">📋</span> Audit Logs</Link>
                    <Link to={`/${ADMIN_PATH}/system`} className="nav-item"><span className="nav-icon">⚙️</span> System</Link>
                </nav>
            </aside>

            <main className="admin-main">
                <header className="admin-header">
                    <h1>Audit Logs</h1>
                </header>

                <div className="filters-bar">
                    <select
                        className="filter-select"
                        value={filter.action_type}
                        onChange={(e) => setFilter({ action_type: e.target.value })}
                    >
                        <option value="">All Actions</option>
                        <option value="login">Login</option>
                        <option value="logout">Logout</option>
                        <option value="ban_create">Ban Created</option>
                        <option value="ban_revoke">Ban Revoked</option>
                        <option value="report_action">Report Action</option>
                        <option value="session_kick">Session Kick</option>
                        <option value="room_kill">Room Kill</option>
                    </select>
                </div>

                <div className="admin-table-container">
                    <table className="admin-table">
                        <thead>
                            <tr>
                                <th>Timestamp</th>
                                <th>Admin</th>
                                <th>Action</th>
                                <th>Target</th>
                                <th>IP Address</th>
                            </tr>
                        </thead>
                        <tbody>
                            {loading ? (
                                <tr><td colSpan="5" style={{ textAlign: 'center', padding: '2rem' }}>Loading...</td></tr>
                            ) : logs.length === 0 ? (
                                <tr><td colSpan="5" style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>No audit logs found</td></tr>
                            ) : logs.map((log) => (
                                <tr key={log.id}>
                                    <td>{new Date(log.timestamp).toLocaleString()}</td>
                                    <td><strong>{log.admin_username}</strong></td>
                                    <td>
                                        <span className={`badge badge-${getActionColor(log.action_type)}`}>
                                            {log.action_type.replace(/_/g, ' ')}
                                        </span>
                                    </td>
                                    <td>
                                        {log.target_type && (
                                            <code>{log.target_type}: {log.target_id}</code>
                                        )}
                                    </td>
                                    <td><code>{log.ip_address || '-'}</code></td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </main>
        </div>
    );
}

export default AdminAuditLogs;
