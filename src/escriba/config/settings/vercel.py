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

# Email: com EMAIL_HOST_USER definido na Vercel, envia de verdade por SMTP (padrão: Brevo,
# plano gratuito). Sem a variável, cai no log da função e não sai para ninguém.
if env("EMAIL_HOST_USER", default=""):
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": env("EMAIL_HOST", default="smtp-relay.brevo.com"),
                "port": env.int("EMAIL_PORT", default=587),
                "username": env("EMAIL_HOST_USER"),
                "password": env("EMAIL_HOST_PASSWORD", default=""),
                "use_tls": True,
                "timeout": 10,
            },
        }
    }
else:
    MAILERS = {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}

# A função não vê o STATIC_ROOT e a CDN pode não ter os arquivos: o WhiteNoise serve os
# estáticos direto das pastas do código (src/escriba/static e o PDF.js versionado).
WHITENOISE_USE_FINDERS = True

# Teste na Vercel: 2FA (TOTP) obrigatório para professor e administrador DESLIGADO por
# padrão, para facilitar a experimentação. Produção (Lightsail) mantém o 2FA obrigatório
# (ADR 0017). Para religar aqui: MFA_OBRIGATORIO=true nas variáveis da Vercel.
MFA_OBRIGATORIO = env.bool("MFA_OBRIGATORIO", default=False)
