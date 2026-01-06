/**
 * Reports Page
 * Table-based report management
 * Mark as resolved, filter, pagination
 */

import { useState, useEffect, useCallback } from 'react';
import { API_ENDPOINTS } from '../../utils/constants';
import './Admin.css';

function Reports() {
    const [reports, setReports] = useState([]);
    const [loading, setLoading] = useState(true);
    const [filter, setFilter] = useState('pending');
    const [error, setError] = useState(null);

    // Fetch reports
    const fetchReports = useCallback(async () => {
        setLoading(true);
        setError(null);

        try {
            const params = new URLSearchParams();
            if (filter && filter !== 'all') {
                params.append('status', filter);
            }

            const response = await fetch(
                `${API_ENDPOINTS.ADMIN.REPORTS}?${params.toString()}`,
                { credentials: 'include' }
            );

            if (!response.ok) throw new Error('Failed to fetch reports');

            const data = await response.json();
            setReports(data.results || data || []);
        } catch (err) {
            setError(err.message);
            setReports([]);
        } finally {
            setLoading(false);
        }
    }, [filter]);

    useEffect(() => {
        fetchReports();
    }, [fetchReports]);

    // Mark as resolved
    const handleResolve = async (reportId) => {
        try {
            const response = await fetch(
                `${API_ENDPOINTS.ADMIN.REPORTS}${reportId}/review/`,
                {
                    method: 'POST',
                    credentials: 'include',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ notes: 'Resolved by admin' }),
                }
            );

            if (response.ok) {
                fetchReports();
            }
        } catch (err) {
            console.error('Failed to resolve report:', err);
        }
    };

    // Format date
    const formatDate = (dateString) => {
        if (!dateString) return '-';
        return new Date(dateString).toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
        });
    };

    // Truncate session ID
    const truncateId = (id) => {
        if (!id) return '-';
        return id.length > 12 ? `${id.substring(0, 12)}...` : id;
    };

    return (
        <div>
            {/* Page Header */}
            <header className="page-intro">
                <h1 className="page-title">Reports</h1>
                <p className="page-description">Review and manage user reports</p>
            </header>

            {/* Table Container */}
            <div className="data-wrap">
                <div className="action-bar">
                    <div style={{ display: 'flex', gap: '12px' }}>
                        <select
                            className="input-minimal"
                            value={filter}
                            onChange={(e) => setFilter(e.target.value)}
                        >
                            <option value="pending">Pending</option>
                            <option value="reviewed">Reviewed</option>
                            <option value="dismissed">Dismissed</option>
                            <option value="all">All Reports</option>
                        </select>
                    </div>

                    <button className="btn-action outline" onClick={fetchReports}>
                        Refresh
                    </button>
                </div>

                {/* Error State */}
                {error && (
                    <div style={{
                        padding: '16px 28px',
                        background: 'var(--clr-danger-bg)',
                        color: 'var(--clr-danger)',
                        fontSize: '14px',
                        borderBottom: '1px solid var(--border-subtle)'
                    }}>
                        {error}
                    </div>
                )}

                {loading ? (
                    <div className="loading-spinner">
                        <div className="spinner"></div>
                    </div>
                ) : reports.length === 0 ? (
                    <div className="state-empty">
                        <div className="state-icon">📋</div>
                        <h3 className="state-msg">No {filter} reports</h3>
                        <p className="state-hint">
                            {filter === 'pending'
                                ? 'All caught up! No pending reports to review.'
                                : 'No reports match your current filter.'}
                        </p>
                    </div>
                ) : (
                    <table className="rich-table">
                        <thead>
                            <tr>
                                <th>Report ID</th>
                                <th>Reason</th>
                                <th>Session ID</th>
                                <th>Status</th>
                                <th>Created At</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {reports.map((report) => (
                                <tr key={report.id}>
                                    <td>
                                        <span style={{ fontWeight: 600, color: 'var(--text-soft)' }}>#{report.id}</span>
                                    </td>
                                    <td>{report.reason}</td>
                                    <td>
                                        <code>{truncateId(report.reported_session)}</code>
                                    </td>
                                    <td>
                                        <span className={`dot-badge ${report.status === 'pending' ? 'pending' : report.status === 'dismissed' ? 'muted' : 'resolved'}`}>
                                            {report.status}
                                        </span>
                                    </td>
                                    <td style={{ color: 'var(--text-soft)', fontSize: '13px' }}>
                                        {formatDate(report.created_at)}
                                    </td>
                                    <td>
                                        {report.status === 'pending' ? (
                                            <button
                                                className="btn-action primary"
                                                onClick={() => handleResolve(report.id)}
                                            >
                                                Resolve
                                            </button>
                                        ) : (
                                            <span style={{ color: 'var(--text-muted)', fontSize: '12px' }}>Reviewed</span>
                                        )}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}
            </div>
        </div>
    );
}

export default Reports;
