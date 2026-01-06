/**
 * Protected route wrapper for admin pages.
 */

import { Navigate } from 'react-router-dom';
import { useAdmin } from '../../context/AdminContext';
import Spinner from '../common/Spinner';

function ProtectedAdminRoute({ children }) {
    const { isAuthenticated, isLoading } = useAdmin();

    if (isLoading) {
        return (
            <div style={{
                minHeight: '100vh',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
            }}>
                <Spinner size="xl" />
            </div>
        );
    }

    if (!isAuthenticated) {
        return <Navigate to="/secure-admin-panel/login" replace />;
    }

    return children;
}

export default ProtectedAdminRoute;
