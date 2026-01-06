/**
 * Overview Dashboard
 * Live metrics + Queue breakdown
 * Clean, soft, professional design
 */

import { useAdminWebSocket } from '../../hooks/useAdminWebSocket';
import './Admin.css';

function Overview() {
    const { stats, isConnected, error } = useAdminWebSocket();

    return (
        <div>
            {/* Page Header */}
            <header className="page-intro">
                <h1 className="page-title">
                    Dashboard Overview
                    {isConnected && (
                        <span className="live-indicator">
                            <span className="live-dot"></span>
                            Live
                        </span>
                    )}
                </h1>
                <p className="page-description">Monitor system activity in real-time</p>
            </header>

            {/* Error State */}
            {error && (
                <div style={{
                    padding: '16px 20px',
                    background: 'var(--clr-danger-bg)',
                    borderRadius: 'var(--radius-md)',
                    color: 'var(--clr-danger)',
                    fontSize: '14px',
                    marginBottom: '32px',
                    border: '1px solid var(--border-subtle)'
                }}>
                    ⚠️ {error}
                </div>
            )}

            {/* Live Metrics */}
            <section className="stats-row">
                <div className="stat-unit">
                    <span className="stat-meta">Live Online Users</span>
                    <div className="stat-val">{stats.online_users}</div>
                </div>

                <div className="stat-unit">
                    <span className="stat-meta">Active Rooms</span>
                    <div className="stat-val">{stats.active_rooms}</div>
                </div>

                <div className="stat-unit">
                    <span className="stat-meta">In Queue</span>
                    <div className="stat-val">{stats.in_queue}</div>
                </div>

                <div className="stat-unit danger">
                    <span className="stat-meta">Pending Reports</span>
                    <div className="stat-val">{stats.pending_reports}</div>
                </div>
            </section>

            {/* Queue Breakdown */}
            <section className="sub-section">
                <h2 className="sub-title">Queue Breakdown</h2>

                <div className="grid-trinity">
                    <div className="grid-item">
                        <div className="item-icon video">🎥</div>
                        <div className="item-info">
                            <span className="item-label">Video</span>
                            <div className="item-value">{stats.queue_video}</div>
                        </div>
                    </div>

                    <div className="grid-item">
                        <div className="item-icon audio">🎧</div>
                        <div className="item-info">
                            <span className="item-label">Audio</span>
                            <div className="item-value">{stats.queue_audio}</div>
                        </div>
                    </div>

                    <div className="grid-item">
                        <div className="item-icon text">💬</div>
                        <div className="item-info">
                            <span className="item-label">Text</span>
                            <div className="item-value">{stats.queue_text}</div>
                        </div>
                    </div>
                </div>
            </section>

            {/* Connection Status */}
            {!isConnected && !error && (
                <footer style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '12px',
                    color: 'var(--text-muted)',
                    fontSize: '14px',
                    marginTop: '40px'
                }}>
                    <span className="spinner" style={{ width: '18px', height: '18px', borderWidth: '2px' }}></span>
                    Establishing live connection...
                </footer>
            )}
        </div>
    );
}

export default Overview;
