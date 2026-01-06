"""
Settings package initialization.
Default to development settings.
"""

import os

# Install PyMySQL as MySQLdb
import pymysql
pymysql.install_as_MySQLdb()

environment = os.getenv('DJANGO_ENV', 'development')

if environment == 'production':
    from .production import *
else:
    from .development import *
