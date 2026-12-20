#!/bin/sh
# Build do ambiente de teste na Vercel: gera CSS, PDF.js, catálogo de mensagens,
# estáticos e aplica as migrações no banco (Neon) apontado por DATABASE_URL.
set -ex
export DJANGO_SETTINGS_MODULE=escriba.config.settings.vercel
export PYTHONPATH="$PWD/src"

# Diagnóstico para o log de build da Vercel.
command -v python3 python uv pip pip3 || true
python3 --version || true
if ! command -v uv >/dev/null 2>&1; then
  python3 -m pip install --quiet --user uv || python3 -m pip install --quiet --break-system-packages uv
  export PATH="$HOME/.local/bin:$PATH"
fi
# O projeto exige Python 3.13: o uv baixa um se o do ambiente for mais antigo.
UV_PROJECT_ENVIRONMENT="$PWD/.venv" uv sync --locked --no-dev
. .venv/bin/activate

python scripts/tailwind.py build
python scripts/pdfjs.py
# O ambiente de build não tem gettext (msgfmt): compila o .po com polib.
uv pip install --quiet polib
python - <<'PY'
import pathlib, polib
for po in pathlib.Path("src/escriba/locale").rglob("*.po"):
    polib.pofile(str(po)).save_as_mofile(str(po.with_suffix(".mo")))
PY
export PDFJS_CACHE="${PDFJS_CACHE:-$PWD/.cache/pdfjs}"
python manage.py collectstatic --noinput
python manage.py migrate --noinput
