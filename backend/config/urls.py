"""
URL Configuration for Anonymous Real-Time Communication Platform.
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings

urlpatterns = [
    # Django admin (disabled by default, use custom admin)
    # path('admin/', admin.site.urls),
    
    # Custom admin panel API (legacy)
    path(f'{settings.ADMIN_URL_PATH}/api/', include('apps.admin_panel.urls')),
    
    # New advanced admin dashboard API
    path(f'{settings.ADMIN_URL_PATH}/api/v2/', include('apps.admin_dashboard.urls')),
    
    # Core API endpoints
    path('api/', include('apps.core.urls')),
]

# Custom 404 and 500 handlers
handler404 = 'apps.core.views.custom_404'
handler500 = 'apps.core.views.custom_500'
