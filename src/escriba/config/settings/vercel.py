"""Ambiente de TESTE na Vercel (não é a produção; ver ADR 0015).

Só para experimentar o sistema com dados fictícios (popular_dev). Limitações
conhecidas da plataforma: corpo de requisição de 4,5 MB, sem disco persistente
(os envios ficam em /tmp e somem) e sem container para o sanitizador de PDF.
"""

from .prod import *  # noqa: F403
from .prod import BASE_DIR, env

# Sem manifest: o staticfiles.json não chega à função (os estáticos vão para a CDN).
# Os estáticos saem do build direto para public/, que a CDN da Vercel serve em /static/.
STATIC_ROOT = BASE_DIR / "public" / "static"
STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Sem disco persistente: PDFs enviados valem só enquanto a instância vive.
MEDIA_ROOT = env.path("MEDIA_ROOT", default="/tmp/escriba-media")

# Funções serverless: sem conexão persistente.
DATABASES["default"]["CONN_MAX_AGE"] = 0  # noqa: F405

# Email de teste: vai para o log da função, não sai para ninguém.
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}

# A função não vê o STATIC_ROOT e a CDN pode não ter os arquivos: o WhiteNoise serve os
# estáticos direto das pastas do código (src/escriba/static e o PDF.js versionado).
WHITENOISE_USE_FINDERS = True
