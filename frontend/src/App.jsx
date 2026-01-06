import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import { SessionProvider } from './context/SessionContext'
import { AdminProvider } from './context/AdminContext'

// Pages
import Home from './pages/Home'
import VideoRoom from './pages/VideoRoom'
import AudioRoom from './pages/AudioRoom'
import TextRoom from './pages/TextRoom'
import VideoCall from './pages/VideoCall'

// Admin Pages (Clean UI)
import AdminLogin from './pages/admin/Login'
import AdminLayout from './pages/admin/AdminLayout'
import Overview from './pages/admin/Overview'
import Reports from './pages/admin/Reports'
import Bans from './pages/admin/Bans'

// Components
import ProtectedAdminRoute from './components/admin/ProtectedAdminRoute'

function App() {
    return (
        <Router>
            <SessionProvider>
                <Routes>
                    {/* Public Routes */}
                    <Route path="/" element={<Home />} />
                    <Route path="/video" element={<VideoRoom />} />
                    <Route path="/audio" element={<AudioRoom />} />
                    <Route path="/text" element={<TextRoom />} />
                    <Route path="/videocall" element={<VideoCall />} />

                    {/* Admin Routes */}
                    <Route path="/secure-admin-panel/*" element={
                        <AdminProvider>
                            <Routes>
                                <Route path="login" element={<AdminLogin />} />

                                {/* Protected Admin with Layout */}
                                <Route element={
                                    <ProtectedAdminRoute>
                                        <AdminLayout />
                                    </ProtectedAdminRoute>
                                }>
                                    <Route path="overview" element={<Overview />} />
                                    <Route path="reports" element={<Reports />} />
                                    <Route path="bans" element={<Bans />} />
                                    <Route path="dashboard" element={<Navigate to="/secure-admin-panel/overview" replace />} />
                                </Route>

                                <Route path="*" element={<AdminLogin />} />
                            </Routes>
                        </AdminProvider>
                    } />
                </Routes>
            </SessionProvider>
        </Router>
    )
}

export default App


