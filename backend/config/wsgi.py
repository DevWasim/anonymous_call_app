"""
WSGI config for Anonymous Real-Time Communication Platform.
Fallback for HTTP-only deployments.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()
