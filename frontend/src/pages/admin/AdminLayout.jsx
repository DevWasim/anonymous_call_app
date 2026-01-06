/**
 * Admin Layout Component
 * Clean sidebar layout with Overview, Reports, Bans navigation
 */

import { NavLink, Outlet } from 'react-router-dom';
import { useAdmin } from '../../context/AdminContext';
import './Admin.css';

function AdminLayout() {
    const { admin, logout } = useAdmin();

    return (
        <div className="admin-app">
            {/* Sidebar Navigation */}
            <aside className="admin-sidebar">
                <div className="sidebar-header">
                    <h1 className="sidebar-title">Admin Panel</h1>
                </div>

                <nav className="sidebar-nav">
                    <NavLink
                        to="/secure-admin-panel/overview"
                        className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                    >
                        <span className="nav-icon">📊</span>
                        <span>Overview</span>
                    </NavLink>

                    <NavLink
                        to="/secure-admin-panel/reports"
                        className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                    >
                        <span className="nav-icon">📋</span>
                        <span>Reports</span>
                    </NavLink>

                    <NavLink
                        to="/secure-admin-panel/bans"
                        className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                    >
                        <span className="nav-icon">🚫</span>
                        <span>Bans</span>
                    </NavLink>
                </nav>
            </aside>

            {/* Main Area */}
            <main className="admin-main">
                {/* Top Header / Identity Area */}
                <header className="admin-header">
                    <div className="header-profile">
                        <div className="profile-info">
                            <p className="profile-name">{admin?.username || 'admin'}</p>
                            <p className="profile-role">Administrator</p>
                        </div>
                        <div className="profile-avatar">
                            {admin?.username?.charAt(0).toUpperCase() || 'A'}
                        </div>
                        <button onClick={logout} className="btn-logout">
                            Logout
                        </button>
                    </div>
                </header>

                {/* Page Content */}
                <div className="admin-content">
                    <Outlet />
                </div>
            </main>
        </div>
    );
}

export default AdminLayout;
