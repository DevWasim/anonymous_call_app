/**
 * Admin Bans Management page - Create, view, and revoke bans
 */

import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useAdmin } from '../../context/AdminContext';
import './AdminDashboard.css';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const ADMIN_PATH = import.meta.env.VITE_ADMIN_PATH || 'secure-admin-panel';

function AdminBans() {
    const { isAuthenticated } = useAdmin();
    const [bans, setBans] = useState([]);
    const [loading, setLoading] = useState(true);
    const [filter, setFilter] = useState({ type: '', active: '' });
    const [showCreateModal, setShowCreateModal] = useState(false);
    const [newBan, setNewBan] = useState({
        ban_type: 'ip_hash',
        ban_value: '',
        reason: '',
        is_permanent: false,
        duration_hours: 24,
    });

    // ─────────────────────────────────────────────────────────────
    // Fetch Bans
    // ─────────────────────────────────────────────────────────────

    const fetchBans = useCallback(async () => {
        setLoading(true);
        try {
            const params = new URLSearchParams();
            if (filter.type) params.append('type', filter.type);
            if (filter.active) params.append('active', filter.active);

            const res = await fetch(
                `${API_BASE}/${ADMIN_PATH}/api/v2/bans/?${params.toString()}`,
                { credentials: 'include' }
            );

            if (res.ok) {
                const data = await res.json();
                setBans(data.results || data);
            }
        } catch (err) {
            console.error('Failed to fetch bans:', err);
        } finally {
            setLoading(false);
        }
    }, [filter]);

    useEffect(() => {
        if (isAuthenticated) {
            fetchBans();
        }
    }, [isAuthenticated, fetchBans]);

    // ─────────────────────────────────────────────────────────────
    // Create Ban
    // ─────────────────────────────────────────────────────────────

    const handleCreateBan = async () => {
        if (!newBan.ban_value || !newBan.reason) return;

        try {
            const res = await fetch(`${API_BASE}/${ADMIN_PATH}/api/v2/bans/`, {
                method: 'POST',
                credentials: 'include',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(newBan),
            });

            if (res.ok) {
                setShowCreateModal(false);
                setNewBan({
                    ban_type: 'ip_hash',
                    ban_value: '',
                    reason: '',
                    is_permanent: false,
                    duration_hours: 24,
                });
                fetchBans();
            }
        } catch (err) {
            console.error('Failed to create ban:', err);
        }
    };

    // ─────────────────────────────────────────────────────────────
    // Revoke Ban
    // ─────────────────────────────────────────────────────────────

    const handleRevoke = async (banId) => {
        if (!confirm('Are you sure you want to revoke this ban?')) return;

        try {
            const res = await fetch(
                `${API_BASE}/${ADMIN_PATH}/api/v2/bans/${banId}/revoke/`,
                {
                    method: 'POST',
                    credentials: 'include',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ reason: 'Manual revocation' }),
                }
            );

            if (res.ok) {
                fetchBans();
            }
        } catch (err) {
            console.error('Failed to revoke ban:', err);
        }
    };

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
                    <Link to={`/${ADMIN_PATH}/overview`} className="nav-item">
                        <span className="nav-icon">📊</span> Overview
                    </Link>
                    <Link to={`/${ADMIN_PATH}/sessions`} className="nav-item">
                        <span className="nav-icon">👥</span> Sessions
                    </Link>
                    <Link to={`/${ADMIN_PATH}/reports`} className="nav-item">
                        <span className="nav-icon">🚨</span> Reports
                    </Link>
                    <Link to={`/${ADMIN_PATH}/bans`} className="nav-item active">
                        <span className="nav-icon">🚫</span> Bans
                    </Link>
                    <Link to={`/${ADMIN_PATH}/analytics`} className="nav-item">
                        <span className="nav-icon">📈</span> Analytics
                    </Link>
                    <Link to={`/${ADMIN_PATH}/audit`} className="nav-item">
                        <span className="nav-icon">📋</span> Audit Logs
                    </Link>
                    <Link to={`/${ADMIN_PATH}/system`} className="nav-item">
                        <span className="nav-icon">⚙️</span> System
                    </Link>
                </nav>
            </aside>

            {/* Main Content */}
            <main className="admin-main">
                <header className="admin-header">
                    <h1>Bans Management</h1>
                    <button
                        className="action-btn action-btn-primary"
                        onClick={() => setShowCreateModal(true)}
                    >
                        + Create Ban
                    </button>
                </header>

                {/* Filters */}
                <div className="filters-bar">
                    <select
                        className="filter-select"
                        value={filter.type}
                        onChange={(e) => setFilter({ ...filter, type: e.target.value })}
                    >
                        <option value="">All Types</option>
                        <option value="ip_hash">IP Hash</option>
                        <option value="fingerprint">Fingerprint</option>
                        <option value="session">Session</option>
                    </select>

                    <select
                        className="filter-select"
                        value={filter.active}
                        onChange={(e) => setFilter({ ...filter, active: e.target.value })}
                    >
                        <option value="">All Status</option>
                        <option value="true">Active</option>
                        <option value="false">Expired/Revoked</option>
                    </select>
                </div>

                {/* Bans Table */}
                <div className="admin-table-container">
                    <table className="admin-table">
                        <thead>
                            <tr>
                                <th>ID</th>
                                <th>Type</th>
                                <th>Value</th>
                                <th>Status</th>
                                <th>Expires</th>
                                <th>Created By</th>
                                <th>Action</th>
                            </tr>
                        </thead>
                        <tbody>
                            {loading ? (
                                <tr>
                                    <td colSpan="7" style={{ textAlign: 'center', padding: '2rem' }}>
                                        Loading...
                                    </td>
                                </tr>
                            ) : bans.length === 0 ? (
                                <tr>
                                    <td colSpan="7" style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>
                                        No bans found
                                    </td>
                                </tr>
                            ) : (
                                bans.map((ban) => (
                                    <tr key={ban.id}>
                                        <td>#{ban.id}</td>
                                        <td>
                                            <span className="badge badge-pending">{ban.ban_type}</span>
                                        </td>
                                        <td><code>{ban.ban_value?.slice(0, 16)}...</code></td>
                                        <td>
                                            <span className={`badge ${ban.is_active ? 'badge-danger' : 'badge-revoked'}`}>
                                                {ban.is_revoked ? 'Revoked' : ban.is_permanent ? 'Permanent' : 'Active'}
                                            </span>
                                        </td>
                                        <td>
                                            {ban.is_permanent
                                                ? 'Never'
                                                : ban.expires_at
                                                    ? new Date(ban.expires_at).toLocaleString()
                                                    : '-'}
                                        </td>
                                        <td>{ban.created_by_username || 'System'}</td>
                                        <td>
                                            {ban.is_active && !ban.is_revoked && (
                                                <button
                                                    className="action-btn action-btn-danger"
                                                    onClick={() => handleRevoke(ban.id)}
                                                >
                                                    Revoke
                                                </button>
                                            )}
                                        </td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>

                {/* Create Ban Modal */}
                {showCreateModal && (
                    <div className="modal-overlay" onClick={() => setShowCreateModal(false)}>
                        <div className="modal-content" onClick={(e) => e.stopPropagation()}>
                            <h3>Create New Ban</h3>

                            <div className="modal-section">
                                <label>Ban Type:</label>
                                <select
                                    className="filter-select"
                                    value={newBan.ban_type}
                                    onChange={(e) => setNewBan({ ...newBan, ban_type: e.target.value })}
                                >
                                    <option value="ip_hash">IP Hash</option>
                                    <option value="fingerprint">Fingerprint</option>
                                    <option value="session">Session</option>
                                </select>
                            </div>

                            <div className="modal-section">
                                <label>Ban Value (Hash):</label>
                                <input
                                    type="text"
                                    className="filter-input"
                                    style={{ width: '100%' }}
                                    value={newBan.ban_value}
                                    onChange={(e) => setNewBan({ ...newBan, ban_value: e.target.value })}
                                    placeholder="Enter IP hash, fingerprint, or session ID"
                                />
                            </div>

                            <div className="modal-section">
                                <label>Reason:</label>
                                <textarea
                                    className="filter-input"
                                    style={{ width: '100%', minHeight: '80px' }}
                                    value={newBan.reason}
                                    onChange={(e) => setNewBan({ ...newBan, reason: e.target.value })}
                                    placeholder="Reason for ban..."
                                />
                            </div>

                            <div className="modal-section">
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={newBan.is_permanent}
                                        onChange={(e) => setNewBan({ ...newBan, is_permanent: e.target.checked })}
                                    />{' '}
                                    Permanent Ban
                                </label>
                            </div>

                            {!newBan.is_permanent && (
                                <div className="modal-section">
                                    <label>Duration (hours):</label>
                                    <input
                                        type="number"
                                        className="filter-input"
                                        value={newBan.duration_hours}
                                        onChange={(e) => setNewBan({ ...newBan, duration_hours: parseInt(e.target.value) })}
                                        min="1"
                                        max="8760"
                                    />
                                </div>
                            )}

                            <div className="modal-actions">
                                <button
                                    className="action-btn action-btn-danger"
                                    onClick={handleCreateBan}
                                    disabled={!newBan.ban_value || !newBan.reason}
                                >
                                    Create Ban
                                </button>
                                <button className="action-btn" onClick={() => setShowCreateModal(false)}>
                                    Cancel
                                </button>
                            </div>
                        </div>
                    </div>
                )}
            </main>

            <style>{`
        .modal-overlay {
          position: fixed;
          inset: 0;
          background: rgba(0, 0, 0, 0.7);
          display: flex;
          align-items: center;
          justify-content: center;
          z-index: 1000;
        }
        .modal-content {
          background: #1a1a24;
          border: 1px solid rgba(255, 255, 255, 0.1);
          border-radius: 0.75rem;
          padding: 1.5rem;
          width: 100%;
          max-width: 500px;
        }
        .modal-content h3 {
          margin: 0 0 1.5rem;
          color: #f8fafc;
        }
        .modal-section {
          margin-bottom: 1rem;
        }
        .modal-section label {
          display: block;
          font-size: 0.85rem;
          color: #94a3b8;
          margin-bottom: 0.5rem;
        }
        .modal-actions {
          display: flex;
          gap: 0.75rem;
          margin-top: 1.5rem;
        }
      `}</style>
        </div>
    );
}

export default AdminBans;
