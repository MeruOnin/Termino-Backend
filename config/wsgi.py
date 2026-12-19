import os

from django.core.wsgi import get_wsgi_application

# Render runs the production settings by default. Local manage.py still uses dev settings.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_wsgi_application()
