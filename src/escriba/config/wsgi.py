import os
import sys
from pathlib import Path

from django.core.wsgi import get_wsgi_application

# A Vercel carrega este arquivo pelo caminho; o pacote escriba fica em src/.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# Na Vercel (ambiente de teste) as settings de teste valem em vez das de produção.
_settings = "escriba.config.settings.vercel" if os.environ.get("VERCEL") else "escriba.config.settings.prod"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", _settings)

application = get_wsgi_application()
