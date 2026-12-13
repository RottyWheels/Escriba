# syntax=docker/dockerfile:1
# Imagem do Escriba (ADR 0019): Python 3.13, uv e um usuário sem privilégios.
#
#   dev   -> desenvolvimento (compose.yaml): dependências de dev, código montado do host
#   e2e   -> testes ponta a ponta: dev mais Playwright, Chromium e axe-core
#   prod  -> produção: só dependências de runtime, CSS gerado e gunicorn
#
# A imagem base é fixada por digest; o Dependabot atualiza.

ARG PYTHON_IMAGE=python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

# ------------------------------------------------------------------ base
FROM ${PYTHON_IMAGE} AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    TAILWIND_CACHE=/opt/tailwind \
    PDFJS_CACHE=/opt/pdfjs \
    PATH="/opt/venv/bin:$PATH"

# uv vem do PyPI, na versão fixada.
RUN pip install --no-cache-dir --root-user-action=ignore uv==0.11.32

RUN groupadd --gid 1000 escriba \
    && useradd --uid 1000 --gid escriba --create-home --shell /usr/sbin/nologin escriba \
    && install -d -o escriba -g escriba /app /opt/venv /opt/tailwind /opt/pdfjs

WORKDIR /app

# ------------------------------------------------------------------- dev
FROM base AS dev

# gettext: makemessages e compilemessages do catálogo de mensagens (ADR 0025).
# Fica só no dev e no assets; a imagem de produção recebe o .mo já compilado.
RUN apt-get update \
    && apt-get install -y --no-install-recommends gettext \
    && rm -rf /var/lib/apt/lists/*

USER escriba

# Dependências primeiro, para aproveitar o cache das camadas.
COPY --chown=escriba:escriba pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-install-project

COPY --chown=escriba:escriba scripts/tailwind.py scripts/tailwind.py
RUN python scripts/tailwind.py baixar

COPY --chown=escriba:escriba scripts/pdfjs.py scripts/pdfjs.py
RUN python scripts/pdfjs.py

COPY --chown=escriba:escriba . .
RUN uv sync --locked

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# ---------------------------------------------------------------- assets
FROM dev AS assets
RUN python scripts/tailwind.py build
# Compila o catálogo de mensagens (.po -> .mo); o .mo não vai para o Git.
RUN cd src/escriba && django-admin compilemessages

# ------------------------------------------------------------------- e2e
# Testes ponta a ponta (ADR 0016): o dev mais o Playwright com o Chromium e o axe-core.
# Fica fora da imagem de produção e do compose padrão (perfil e2e).
FROM dev AS e2e

ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    AXE_CACHE=/opt/axe

RUN uv sync --locked --group e2e

USER root
# Só o Chromium headless e as bibliotecas do sistema de que ele precisa. O Node.js
# embutido no Playwright precisa da libatomic, que a imagem slim não traz.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o escriba -g escriba /opt/axe \
    && chmod -R a+rX /opt/ms-playwright
USER escriba

COPY --chown=escriba:escriba scripts/axe.py scripts/axe.py
RUN python scripts/axe.py

CMD ["pytest", "e2e"]

# ------------------------------------------------------------------ prod
FROM base AS prod

USER escriba

COPY --chown=escriba:escriba pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-dev --no-install-project

COPY --chown=escriba:escriba manage.py ./
COPY --chown=escriba:escriba src ./src
COPY --chown=escriba:escriba --from=assets /app/src/escriba/static/css/app.css ./src/escriba/static/css/app.css
COPY --chown=escriba:escriba --from=assets /opt/pdfjs /opt/pdfjs
COPY --chown=escriba:escriba --from=assets /app/src/escriba/locale ./src/escriba/locale
RUN uv sync --locked --no-dev

# collectstatic não usa segredos nem banco: os valores abaixo valem só para este comando.
RUN DJANGO_SETTINGS_MODULE=escriba.config.settings.prod \
    SECRET_KEY=somente-para-o-collectstatic-durante-o-build-da-imagem-0000000000 \
    ALLOWED_HOSTS=localhost \
    DATABASE_URL=postgres://build:build@localhost:5432/build \
    python manage.py collectstatic --noinput

ENV DJANGO_SETTINGS_MODULE=escriba.config.settings.prod

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/healthz', timeout=4).status == 200 else 1)"]

CMD ["gunicorn", "escriba.config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]
