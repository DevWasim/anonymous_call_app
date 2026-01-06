/**
 * Admin Sessions page - View and control active sessions
 */

import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useAdmin } from '../../context/AdminContext';
import './AdminDashboard.css';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const ADMIN_PATH = import.meta.env.VITE_ADMIN_PATH || 'secure-admin-panel';

function AdminSessions() {
    const { isAuthenticated } = useAdmin();
    const [sessions, setSessions] = useState([]);
    const [rooms, setRooms] = useState([]);
    const [loading, setLoading] = useState(true);
    const [activeTab, setActiveTab] = useState('sessions');

    const fetchData = useCallback(async () => {
        setLoading(true);
        try {
            const [sessionsRes, roomsRes] = await Promise.all([
                fetch(`${API_BASE}/${ADMIN_PATH}/api/v2/sessions/`, { credentials: 'include' }),
                fetch(`${API_BASE}/${ADMIN_PATH}/api/v2/rooms/`, { credentials: 'include' }),
            ]);

            if (sessionsRes.ok) setSessions(await sessionsRes.json());
            if (roomsRes.ok) setRooms(await roomsRes.json());
        } catch (err) {
            console.error('Failed to fetch data:', err);
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        if (isAuthenticated) {
            fetchData();
            const interval = setInterval(fetchData, 10000); // Refresh every 10s
            return () => clearInterval(interval);
        }
    }, [isAuthenticated, fetchData]);

    const handleKickSession = async (sessionHash) => {
        if (!confirm('Kick this session?')) return;

        try {
            await fetch(`${API_BASE}/${ADMIN_PATH}/api/v2/control/kick/`, {
                method: 'POST',
                credentials: 'include',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_id: sessionHash, reason: 'Admin kick' }),
            });
            fetchData();
        } catch (err) {
            console.error('Failed to kick session:', err);
        }
    };

    const handleKillRoom = async (roomId) => {
        if (!confirm('Kill this room?')) return;

        try {
            await fetch(`${API_BASE}/${ADMIN_PATH}/api/v2/control/kill_room/`, {
                method: 'POST',
                credentials: 'include',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ room_id: roomId, reason: 'Admin termination' }),
            });
            fetchData();
        } catch (err) {
            console.error('Failed to kill room:', err);
        }
    };

    return (
        <div className="admin-dashboard">
            <aside className="admin-sidebar">
                <div className="sidebar-header"><h2>Admin Panel</h2></div>
                <nav className="sidebar-nav">
                    <Link to={`/${ADMIN_PATH}/overview`} className="nav-item"><span className="nav-icon">📊</span> Overview</Link>
                    <Link to={`/${ADMIN_PATH}/sessions`} className="nav-item active"><span className="nav-icon">👥</span> Sessions</Link>
                    <Link to={`/${ADMIN_PATH}/reports`} className="nav-item"><span className="nav-icon">🚨</span> Reports</Link>
                    <Link to={`/${ADMIN_PATH}/bans`} className="nav-item"><span className="nav-icon">🚫</span> Bans</Link>
                    <Link to={`/${ADMIN_PATH}/analytics`} className="nav-item"><span className="nav-icon">📈</span> Analytics</Link>
                    <Link to={`/${ADMIN_PATH}/audit`} className="nav-item"><span className="nav-icon">📋</span> Audit Logs</Link>
                    <Link to={`/${ADMIN_PATH}/system`} className="nav-item"><span className="nav-icon">⚙️</span> System</Link>
                </nav>
            </aside>

            <main className="admin-main">
                <header className="admin-header">
                    <h1>Active Sessions & Rooms</h1>
                    <button onClick={fetchData} className="action-btn action-btn-primary">Refresh</button>
                </header>

                {/* Tabs */}
                <div className="filters-bar">
                    <button
                        className={`action-btn ${activeTab === 'sessions' ? 'action-btn-primary' : ''}`}
                        onClick={() => setActiveTab('sessions')}
                    >
                        Sessions ({sessions.length})
                    </button>
                    <button
                        className={`action-btn ${activeTab === 'rooms' ? 'action-btn-primary' : ''}`}
                        onClick={() => setActiveTab('rooms')}
                    >
                        Rooms ({rooms.length})
                    </button>
                </div>

                {/* Sessions Table */}
                {activeTab === 'sessions' && (
                    <div className="admin-table-container">
                        <table className="admin-table">
                            <thead>
                                <tr>
                                    <th>Session Hash</th>
                                    <th>Mode</th>
                                    <th>Room</th>
                                    <th>Connected</th>
                                    <th>IP Hash</th>
                                    <th>Action</th>
                                </tr>
                            </thead>
                            <tbody>
                                {loading ? (
                                    <tr><td colSpan="6" style={{ textAlign: 'center', padding: '2rem' }}>Loading...</td></tr>
                                ) : sessions.length === 0 ? (
                                    <tr><td colSpan="6" style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>No active sessions</td></tr>
                                ) : sessions.map((s, i) => (
                                    <tr key={i}>
                                        <td><code>{s.session_hash}</code></td>
                                        <td><span className="badge badge-pending">{s.mode}</span></td>
                                        <td>{s.room_id || <span style={{ color: '#64748b' }}>Queue</span>}</td>
                                        <td>{s.connected_at}</td>
                                        <td><code>{s.ip_hash}</code></td>
                                        <td>
                                            <button className="action-btn action-btn-danger" onClick={() => handleKickSession(s.session_hash)}>
                                                Kick
                                            </button>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}

                {/* Rooms Table */}
                {activeTab === 'rooms' && (
                    <div className="admin-table-container">
                        <table className="admin-table">
                            <thead>
                                <tr>
                                    <th>Room ID</th>
                                    <th>Mode</th>
                                    <th>Users</th>
                                    <th>Created</th>
                                    <th>Action</th>
                                </tr>
                            </thead>
                            <tbody>
                                {loading ? (
                                    <tr><td colSpan="5" style={{ textAlign: 'center', padding: '2rem' }}>Loading...</td></tr>
                                ) : rooms.length === 0 ? (
                                    <tr><td colSpan="5" style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>No active rooms</td></tr>
                                ) : rooms.map((r, i) => (
                                    <tr key={i}>
                                        <td><code>{r.room_id}</code></td>
                                        <td><span className="badge badge-active">{r.mode}</span></td>
                                        <td>{r.users_count}</td>
                                        <td>{r.created_at}</td>
                                        <td>
                                            <button className="action-btn action-btn-danger" onClick={() => handleKillRoom(r.room_id)}>
                                                Kill
                                            </button>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </main>
        </div>
    );
}

export default AdminSessions;
