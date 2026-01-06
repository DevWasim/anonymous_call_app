"""
Admin Dashboard Permissions - Admin-only access controls.
"""

from rest_framework.permissions import BasePermission


class IsAdminUser(BasePermission):
    """
    Only allow staff/superuser access.
    No public users can access admin endpoints.
    """
    
    message = "Admin access required."
    
    def has_permission(self, request, view):
        return bool(
            request.user and 
            request.user.is_authenticated and 
            (request.user.is_staff or request.user.is_superuser)
        )


class IsSuperUser(BasePermission):
    """
    Only allow superuser access for critical operations.
    """
    
    message = "Superuser access required."
    
    def has_permission(self, request, view):
        return bool(
            request.user and 
            request.user.is_authenticated and 
            request.user.is_superuser
        )
