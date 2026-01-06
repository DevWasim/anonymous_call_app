/**
 * Admin Reports Management page - View and action user reports
 */

import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useAdmin } from '../../context/AdminContext';
import './AdminDashboard.css';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const ADMIN_PATH = import.meta.env.VITE_ADMIN_PATH || 'secure-admin-panel';

function AdminReports() {
    const { isAuthenticated } = useAdmin();
    const [reports, setReports] = useState([]);
    const [loading, setLoading] = useState(true);
    const [filter, setFilter] = useState({ status: '', reason: '' });
    const [selectedReport, setSelectedReport] = useState(null);
    const [actionData, setActionData] = useState({ action: '', notes: '', duration: 24 });

    // ─────────────────────────────────────────────────────────────
    // Fetch Reports
    // ─────────────────────────────────────────────────────────────

    const fetchReports = useCallback(async () => {
        setLoading(true);
        try {
            const params = new URLSearchParams();
            if (filter.status) params.append('status', filter.status);
            if (filter.reason) params.append('reason', filter.reason);

            const res = await fetch(
                `${API_BASE}/${ADMIN_PATH}/api/v2/reports/?${params.toString()}`,
                { credentials: 'include' }
            );

            if (res.ok) {
                const data = await res.json();
                setReports(data.results || data);
            }
        } catch (err) {
            console.error('Failed to fetch reports:', err);
        } finally {
            setLoading(false);
        }
    }, [filter]);

    useEffect(() => {
        if (isAuthenticated) {
            fetchReports();
        }
    }, [isAuthenticated, fetchReports]);

    // ─────────────────────────────────────────────────────────────
    // Take Action
    // ─────────────────────────────────────────────────────────────

    const handleAction = async () => {
        if (!selectedReport || !actionData.action) return;

        try {
            const res = await fetch(
                `${API_BASE}/${ADMIN_PATH}/api/v2/reports/${selectedReport.id}/take_action/`,
                {
                    method: 'POST',
                    credentials: 'include',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        action: actionData.action,
                        admin_notes: actionData.notes,
                        ban_duration_hours: actionData.duration,
                    }),
                }
            );

            if (res.ok) {
                setSelectedReport(null);
                setActionData({ action: '', notes: '', duration: 24 });
                fetchReports();
            }
        } catch (err) {
            console.error('Failed to take action:', err);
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
                    <Link to={`/${ADMIN_PATH}/reports`} className="nav-item active">
                        <span className="nav-icon">🚨</span> Reports
                    </Link>
                    <Link to={`/${ADMIN_PATH}/bans`} className="nav-item">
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
                    <h1>Reports Management</h1>
                </header>

                {/* Filters */}
                <div className="filters-bar">
                    <select
                        className="filter-select"
                        value={filter.status}
                        onChange={(e) => setFilter({ ...filter, status: e.target.value })}
                    >
                        <option value="">All Status</option>
                        <option value="pending">Pending</option>
                        <option value="reviewed">Reviewed</option>
                        <option value="actioned">Actioned</option>
                        <option value="dismissed">Dismissed</option>
                    </select>

                    <select
                        className="filter-select"
                        value={filter.reason}
                        onChange={(e) => setFilter({ ...filter, reason: e.target.value })}
                    >
                        <option value="">All Reasons</option>
                        <option value="harassment">Harassment</option>
                        <option value="spam">Spam</option>
                        <option value="inappropriate">Inappropriate</option>
                        <option value="underage">Underage</option>
                        <option value="threats">Threats</option>
                        <option value="other">Other</option>
                    </select>
                </div>

                {/* Reports Table */}
                <div className="admin-table-container">
                    <table className="admin-table">
                        <thead>
                            <tr>
                                <th>ID</th>
                                <th>Reason</th>
                                <th>Status</th>
                                <th>Reported Session</th>
                                <th>Created</th>
                                <th>Action</th>
                            </tr>
                        </thead>
                        <tbody>
                            {loading ? (
                                <tr>
                                    <td colSpan="6" style={{ textAlign: 'center', padding: '2rem' }}>
                                        Loading...
                                    </td>
                                </tr>
                            ) : reports.length === 0 ? (
                                <tr>
                                    <td colSpan="6" style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>
                                        No reports found
                                    </td>
                                </tr>
                            ) : (
                                reports.map((report) => (
                                    <tr key={report.id}>
                                        <td>#{report.id}</td>
                                        <td>
                                            <span className="badge badge-danger">{report.reason}</span>
                                        </td>
                                        <td>
                                            <span className={`badge badge-${report.status === 'pending' ? 'pending' : report.status === 'actioned' ? 'active' : 'revoked'}`}>
                                                {report.status}
                                            </span>
                                        </td>
                                        <td><code>{report.reported_session_hash?.slice(0, 12)}...</code></td>
                                        <td>{new Date(report.created_at).toLocaleString()}</td>
                                        <td>
                                            {report.status === 'pending' && (
                                                <button
                                                    className="action-btn action-btn-primary"
                                                    onClick={() => setSelectedReport(report)}
                                                >
                                                    Review
                                                </button>
                                            )}
                                        </td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>

                {/* Action Modal */}
                {selectedReport && (
                    <div className="modal-overlay" onClick={() => setSelectedReport(null)}>
                        <div className="modal-content" onClick={(e) => e.stopPropagation()}>
                            <h3>Take Action on Report #{selectedReport.id}</h3>

                            <div className="modal-section">
                                <label>Reason: <strong>{selectedReport.reason}</strong></label>
                                <p>{selectedReport.description || 'No description provided'}</p>
                            </div>

                            <div className="modal-section">
                                <label>Action:</label>
                                <select
                                    className="filter-select"
                                    value={actionData.action}
                                    onChange={(e) => setActionData({ ...actionData, action: e.target.value })}
                                >
                                    <option value="">Select action...</option>
                                    <option value="dismiss">Dismiss</option>
                                    <option value="warning">Issue Warning</option>
                                    <option value="temp_ban">Temporary Ban</option>
                                    <option value="perm_ban">Permanent Ban</option>
                                </select>
                            </div>

                            {actionData.action === 'temp_ban' && (
                                <div className="modal-section">
                                    <label>Ban Duration (hours):</label>
                                    <input
                                        type="number"
                                        className="filter-input"
                                        value={actionData.duration}
                                        onChange={(e) => setActionData({ ...actionData, duration: parseInt(e.target.value) })}
                                        min="1"
                                        max="8760"
                                    />
                                </div>
                            )}

                            <div className="modal-section">
                                <label>Admin Notes:</label>
                                <textarea
                                    className="filter-input"
                                    style={{ width: '100%', minHeight: '80px', resize: 'vertical' }}
                                    value={actionData.notes}
                                    onChange={(e) => setActionData({ ...actionData, notes: e.target.value })}
                                    placeholder="Internal notes..."
                                />
                            </div>

                            <div className="modal-actions">
                                <button
                                    className="action-btn action-btn-primary"
                                    onClick={handleAction}
                                    disabled={!actionData.action}
                                >
                                    Submit Action
                                </button>
                                <button
                                    className="action-btn"
                                    onClick={() => setSelectedReport(null)}
                                >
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
          max-height: 90vh;
          overflow-y: auto;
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

export default AdminReports;
