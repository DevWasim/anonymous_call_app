/**
 * Bans Page
 * Manage user bans (IP or Session)
 * List active/expired bans, add new ban, remove ban
 */

import { useState, useEffect, useCallback } from 'react';
import { API_ENDPOINTS } from '../../utils/constants';
import './Admin.css';

function Bans() {
    const [bans, setBans] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [showAddModal, setShowAddModal] = useState(false);
    const [confirmRemove, setConfirmRemove] = useState(null);

    // Form state for new ban
    const [newBan, setNewBan] = useState({
        target_id: '',
        type: 'session',
        reason: '',
        duration_hours: 24,
    });

    const fetchBans = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const response = await fetch(API_ENDPOINTS.ADMIN.BANS, {
                credentials: 'include',
            });
            if (!response.ok) throw new Error('Failed to fetch bans');
            const data = await response.json();
            setBans(data.results || data || []);
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchBans();
    }, [fetchBans]);

    const handleAddBan = async (e) => {
        e.preventDefault();
        try {
            const response = await fetch(API_ENDPOINTS.ADMIN.BANS, {
                method: 'POST',
                credentials: 'include',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    ...newBan,
                    duration_hours: parseInt(newBan.duration_hours),
                }),
            });

            if (response.ok) {
                setShowAddModal(false);
                setNewBan({ target_id: '', type: 'session', reason: '', duration_hours: 24 });
                fetchBans();
            } else {
                const data = await response.json();
                alert(data.error || 'Failed to add ban');
            }
        } catch (err) {
            console.error('Add ban error:', err);
        }
    };

    const handleRemoveBan = async (banId) => {
        try {
            const response = await fetch(`${API_ENDPOINTS.ADMIN.BANS}${banId}/`, {
                method: 'PATCH',
                credentials: 'include',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ is_active: false }),
            });

            if (response.ok) {
                setConfirmRemove(null);
                fetchBans();
            }
        } catch (err) {
            console.error('Remove ban error:', err);
        }
    };

    const isBanActive = (ban) => {
        if (!ban.is_active) return false;
        if (!ban.expires_at) return true;
        return new Date(ban.expires_at) > new Date();
    };

    const formatDate = (dateString) => {
        if (!dateString) return 'Permanent';
        return new Date(dateString).toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
        });
    };

    return (
        <div>
            {/* Page Header */}
            <header className="page-intro">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', width: '100%' }}>
                    <div>
                        <h1 className="page-title">Bans</h1>
                        <p className="page-description">Manage user bans and restrictions</p>
                    </div>
                    <button className="btn-action primary" onClick={() => setShowAddModal(true)}>
                        + Add New Ban
                    </button>
                </div>
            </header>

            {/* Bans Content */}
            <div className="data-wrap">
                <div className="action-bar">
                    <span style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-soft)' }}>
                        All Active/Expired Restrictions
                    </span>
                    <button className="btn-action outline" onClick={fetchBans}>
                        Refresh
                    </button>
                </div>

                {error && <div style={{ padding: '16px 28px', color: 'var(--clr-danger)' }}>{error}</div>}

                {loading ? (
                    <div className="loading-spinner">
                        <div className="spinner"></div>
                    </div>
                ) : bans.length === 0 ? (
                    <div className="state-empty">
                        <div className="state-icon">🚫</div>
                        <h3 className="state-msg">No bans found</h3>
                        <p className="state-hint">The community is clean! No users are currently restricted.</p>
                    </div>
                ) : (
                    <table className="rich-table">
                        <thead>
                            <tr>
                                <th>Target ID</th>
                                <th>Type</th>
                                <th>Reason</th>
                                <th>Status</th>
                                <th>Expires At</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {bans.map((ban) => (
                                <tr key={ban.id}>
                                    <td><code>{ban.target_id}</code></td>
                                    <td>
                                        <span className={`dot-badge muted`} style={{ textTransform: 'capitalize' }}>
                                            {ban.type}
                                        </span>
                                    </td>
                                    <td>{ban.reason}</td>
                                    <td>
                                        <span className={`dot-badge ${isBanActive(ban) ? 'danger' : 'muted'}`}>
                                            {isBanActive(ban) ? 'Active' : 'Expired'}
                                        </span>
                                    </td>
                                    <td style={{ color: 'var(--text-soft)', fontSize: '13px' }}>
                                        {formatDate(ban.expires_at)}
                                    </td>
                                    <td>
                                        {isBanActive(ban) && (
                                            <button
                                                className="btn-action outline"
                                                onClick={() => setConfirmRemove(ban)}
                                                style={{ color: 'var(--clr-danger)', borderColor: 'hsla(0, 70%, 55%, 0.2)' }}
                                            >
                                                Revoke
                                            </button>
                                        )}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}
            </div>

            {/* Add Ban Modal */}
            {showAddModal && (
                <div className="modal-overlay">
                    <div className="modal" style={{ padding: '32px' }}>
                        <h2 className="sub-title">Add New Ban</h2>
                        <form onSubmit={handleAddBan}>
                            <div style={{ marginBottom: '20px' }}>
                                <label style={{ display: 'block', fontSize: '13px', fontWeight: 600, marginBottom: '8px', color: 'var(--text-soft)' }}>
                                    Target ID (Session ID or IP)
                                </label>
                                <input
                                    type="text"
                                    className="input-minimal"
                                    style={{ width: '100%', boxSizing: 'border-box' }}
                                    value={newBan.target_id}
                                    onChange={(e) => setNewBan({ ...newBan, target_id: e.target.value })}
                                    required
                                    placeholder="Enter target identifier"
                                />
                            </div>

                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginBottom: '20px' }}>
                                <div>
                                    <label style={{ display: 'block', fontSize: '13px', fontWeight: 600, marginBottom: '8px', color: 'var(--text-soft)' }}>
                                        Ban Type
                                    </label>
                                    <select
                                        className="input-minimal"
                                        style={{ width: '100%' }}
                                        value={newBan.type}
                                        onChange={(e) => setNewBan({ ...newBan, type: e.target.value })}
                                    >
                                        <option value="session">Session ID</option>
                                        <option value="ip">IP Address</option>
                                    </select>
                                </div>
                                <div>
                                    <label style={{ display: 'block', fontSize: '13px', fontWeight: 600, marginBottom: '8px', color: 'var(--text-soft)' }}>
                                        Duration (Hours)
                                    </label>
                                    <input
                                        type="number"
                                        className="input-minimal"
                                        style={{ width: '100%', boxSizing: 'border-box' }}
                                        value={newBan.duration_hours}
                                        onChange={(e) => setNewBan({ ...newBan, duration_hours: e.target.value })}
                                        min="1"
                                    />
                                </div>
                            </div>

                            <div style={{ marginBottom: '32px' }}>
                                <label style={{ display: 'block', fontSize: '13px', fontWeight: 600, marginBottom: '8px', color: 'var(--text-soft)' }}>
                                    Reason
                                </label>
                                <textarea
                                    className="input-minimal"
                                    style={{ width: '100%', minHeight: '80px', boxSizing: 'border-box' }}
                                    value={newBan.reason}
                                    onChange={(e) => setNewBan({ ...newBan, reason: e.target.value })}
                                    required
                                    placeholder="Brief reason for restriction"
                                />
                            </div>

                            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px' }}>
                                <button type="button" className="btn-action outline" onClick={() => setShowAddModal(false)}>
                                    Cancel
                                </button>
                                <button type="submit" className="btn-action primary">
                                    Apply Ban
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}

            {/* Confirm Remove Modal */}
            {confirmRemove && (
                <div className="modal-overlay">
                    <div className="modal" style={{ padding: '32px', textAlign: 'center' }}>
                        <div style={{ fontSize: '40px', marginBottom: '16px' }}>🔓</div>
                        <h2 className="sub-title" style={{ marginBottom: '12px' }}>Revoke Ban?</h2>
                        <p style={{ color: 'var(--text-soft)', marginBottom: '32px', fontSize: '15px' }}>
                            Are you sure you want to revoke the restriction for target <code>{confirmRemove.target_id}</code>?
                        </p>
                        <div style={{ display: 'flex', justifyContent: 'center', gap: '12px' }}>
                            <button className="btn-action outline" onClick={() => setConfirmRemove(null)}>
                                Keep Ban
                            </button>
                            <button className="btn-action primary" onClick={() => handleRemoveBan(confirmRemove.id)}>
                                Yes, Revoke
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}

export default Bans;
