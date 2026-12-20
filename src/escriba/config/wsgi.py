import os

from django.core.wsgi import get_wsgi_application

# Na Vercel (ambiente de teste) a Vercel pode carregar este módulo direto, sem passar por api/index.py.
_settings = "escriba.config.settings.vercel" if os.environ.get("VERCEL") else "escriba.config.settings.prod"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", _settings)

application = get_wsgi_application()
