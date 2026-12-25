"""Produção: atrás do Caddy, no Lightsail (ADR 0015 e 0019).

Falha ao iniciar se SECRET_KEY, DATABASE_URL ou ALLOWED_HOSTS não estiverem definidos.
"""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import env

DEBUG = False

if len(SECRET_KEY) < 50:  # noqa: F405
    raise ImproperlyConfigured("SECRET_KEY de produção precisa ter pelo menos 50 caracteres.")

ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Defina ALLOWED_HOSTS em produção.")
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# O Caddy termina o TLS e avisa o protocolo; sem isso o redirect entra em loop.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Um proxy na frente: os limites por IP usam o endereço que ele põe em X-Forwarded-For,
# e não o do próprio proxy, que é o mesmo para todo mundo (ADR 0066).
ALLAUTH_TRUSTED_PROXY_COUNT = 1
SECURE_SSL_REDIRECT = True
# O healthcheck do contêiner fala HTTP direto com o gunicorn.
SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
SESSION_COOKIE_SECURE = True
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "https"  # links nos emails do allauth
CSRF_COOKIE_SECURE = True

# HSTS sem preload no início (ADR 0017). Subdomínios ficam de fora até o domínio
# ser definido, para não afetar outros sites dele.
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31_536_000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False)
SECURE_HSTS_PRELOAD = False
# Avisos do check --deploy calados de propósito, pelos motivos acima.
SILENCED_SYSTEM_CHECKS = ["security.W021"]  # sem preload (ADR 0017)
if not SECURE_HSTS_INCLUDE_SUBDOMAINS:
    SILENCED_SYSTEM_CHECKS.append("security.W005")

STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

DATABASES["default"]["CONN_MAX_AGE"] = env.int("CONN_MAX_AGE", default=60)  # noqa: F405
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True  # noqa: F405

# Email transacional pelo SMTP do Amazon SES (ADR 0017). Credenciais só no .env do servidor.
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": env("EMAIL_HOST", default="email-smtp.sa-east-1.amazonaws.com"),
            "port": env.int("EMAIL_PORT", default=587),
            "username": env("EMAIL_HOST_USER", default=""),
            "password": env("EMAIL_HOST_PASSWORD", default=""),
            "use_tls": True,
            "timeout": 10,
        },
    }
}
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Escriba <nao-responda@localhost>")
