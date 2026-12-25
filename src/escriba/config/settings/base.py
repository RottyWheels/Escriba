"""Configuração comum a todos os ambientes.

Valores que mudam por ambiente ou que são segredos vêm de variáveis de ambiente
(django-environ). Nenhum segredo fica no repositório (ADR 0019).
"""

import os
from pathlib import Path

import environ
from django.utils.csp import CSP

# src/escriba/
PACKAGE_DIR = Path(__file__).resolve().parent.parent.parent
# raiz do repositório
BASE_DIR = PACKAGE_DIR.parent.parent

env = environ.Env()

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
# Endereço público do site, sem barra final: links e logo dos emails.
SITE_URL = env("SITE_URL", default="http://localhost:8000").rstrip("/")

# Teto de uma requisição inteira (ADR 0060): o maior arquivo aceito (PDF de 10 MB) e
# folga para o resto do formulário. Os limites de cada arquivo ficam nos serviços.
LIMITE_DA_REQUISICAO = 12 * 1024 * 1024

# ------------------------------------------------------------------ apps
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Autenticação, verificação de email e MFA (ADR 0017).
    "allauth",
    "allauth.account",
    "allauth.mfa",
    # Módulos do monólito modular (ADR 0011). nucleo fica abaixo de todos.
    "escriba.nucleo",
    "escriba.contas",
    "escriba.atividades",
    "escriba.redacoes",
    "escriba.correcao",
    "escriba.denuncias",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    # Páginas sem cache no navegador (ADR 0067).
    "escriba.nucleo.middleware.PaginasSemCacheMiddleware",
    # Antes do CSRF, que já leria o corpo (ADR 0060).
    "escriba.nucleo.middleware.LimiteDaRequisicaoMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Toda view exige login; as públicas usam @login_not_required (ADR 0016).
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    # Conta suspensa ou encerrada sai daqui sem sessão (ADR 0061).
    "escriba.contas.bloqueio.BloqueioMiddleware",
    # Professor e administrador só passam daqui com o MFA ativo (ADR 0017).
    "escriba.contas.middleware.MFAObrigatorioMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "escriba.config.urls"
WSGI_APPLICATION = "escriba.config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [PACKAGE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.csp",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "escriba.nucleo.contexto.avisos",
                "escriba.nucleo.contexto.tema",
                "escriba.nucleo.contexto.url_base",
            ],
        },
    },
]

# ----------------------------------------------------------------- banco
# PostgreSQL 18 em todos os ambientes; SQLite não é usado (ADR 0014).
DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["ENGINE"] = "django.db.backends.postgresql"
DATABASES["default"]["ATOMIC_REQUESTS"] = False
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ----------------------------------------------------------- autenticação
AUTH_USER_MODEL = "contas.Usuario"
AUTHENTICATION_BACKENDS = ["allauth.account.auth_backends.AuthenticationBackend"]
LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "contas:painel"

# django-allauth (ADR 0017): login por email, verificação obrigatória e
# reautenticação para trocar email, mexer no MFA ou excluir a conta.
ACCOUNT_ADAPTER = "escriba.contas.adaptadores.AdaptadorDeConta"
ACCOUNT_FORMS = {"signup": "escriba.contas.formularios.FormularioDeCadastro"}
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_CHANGE_EMAIL = True
ACCOUNT_REAUTHENTICATION_REQUIRED = True
ACCOUNT_LOGOUT_REDIRECT_URL = "inicio"
ACCOUNT_EMAIL_SUBJECT_PREFIX = "[Escriba] "
# Limites no mesmo cache do allauth: formulário público de denúncia (ADR 0020) e
# tentativas de código de turma por aluno (ADR 0030); envio de PDF e PDF marcado, que
# rodam um processo a cada pedido (ADR 0066).
ACCOUNT_RATE_LIMITS = {
    "denuncia": "5/h/ip",
    "turma_codigo": "10/h/user",
    "pdf_envio": "20/h/user",
    "pdf_marcado": "60/h/user",
    # Folgado: a tela de correção busca o PDF a cada marcação.
    "pdf_baixado": "600/h/user",
}
# Sem "Lembrar de Mim" e com sessão de no máximo 12 horas (ADR 0030, que corrige o 0022).
ACCOUNT_SESSION_REMEMBER = False
SESSION_COOKIE_AGE = 12 * 60 * 60
PASSWORD_RESET_TIMEOUT = 3600

# MFA por TOTP com 10 códigos de recuperação. A passkey opcional do ADR 0017 fica
# para depois (exige HTTPS também em desenvolvimento).
MFA_ADAPTER = "escriba.contas.adaptadores.AdaptadorDeMFA"
MFA_OBRIGATORIO = True  # só settings/vercel.py desliga (teste)
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]
MFA_RECOVERY_CODE_COUNT = 10
MFA_TOTP_ISSUER = "Escriba"

PASSWORD_HASHERS = [
    "escriba.contas.hashers.Argon2EscribaHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Sessões no banco (padrão do Django). Cookies HttpOnly e SameSite=Lax (ADR 0017).
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

# CSP bloqueando (ADR 0017 e revisão do ADR 0013). Os testes E2E falham se alguma tela
# violar a política.
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.NONE],
    "frame-ancestors": [CSP.NONE],
    "img-src": [CSP.SELF, "data:", "blob:"],
    "worker-src": [CSP.SELF, "blob:"],
}

# -------------------------------------------------------------- idioma
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Bahia"
USE_I18N = True
# Catálogo de mensagens do projeto (ADR 0025): o texto-fonte é o português do Brasil.
LOCALE_PATHS = [PACKAGE_DIR / "locale"]
USE_TZ = True

# ----------------------------------------------------------------- cache
# Cache no próprio PostgreSQL: os limites de tentativas do allauth (ACCOUNT_RATE_LIMITS)
# valem para todos os workers do gunicorn, sem Redis (decisão do Edwu, ADR 0017).
# A tabela é criada pela migração nucleo 0003, junto com o migrate.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "nucleo_cache",
        # Com o padrão de 300 entradas, os contadores de tentativas seriam expulsos.
        "OPTIONS": {"MAX_ENTRIES": 100_000},
    }
}

# --------------------------------------------------- arquivos estáticos
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [PACKAGE_DIR / "static"]
# PDF.js baixado e conferido por scripts/pdfjs.py, fora do Git (ADR 0017): servido em
# static/vendor/pdfjs/. No Docker, a pasta vem de PDFJS_CACHE, fora da pasta montada.
PDFJS_STATIC = Path(os.environ.get("PDFJS_CACHE", BASE_DIR / ".cache" / "pdfjs")) / "static"
if PDFJS_STATIC.is_dir():
    STATICFILES_DIRS.append(PDFJS_STATIC)

# PDFs e outros envios ficam fora da pasta pública e são servidos por
# uma view autenticada (ADR 0017 e 0019). Não existe MEDIA_URL.
MEDIA_ROOT = env.path("MEDIA_ROOT", default=BASE_DIR / "media")

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# -------------------------------------------------------------- logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}
