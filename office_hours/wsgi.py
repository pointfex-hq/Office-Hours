"""WSGI entry point for the instructor portal."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "office_hours.settings")
application = get_wsgi_application()
