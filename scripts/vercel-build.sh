#!/bin/sh
# Build do ambiente de teste na Vercel: gera CSS, PDF.js, catálogo de mensagens,
# estáticos e aplica as migrações no banco (Neon) apontado por DATABASE_URL.
set -e
export DJANGO_SETTINGS_MODULE=escriba.config.settings.vercel
export PYTHONPATH="$PWD/src"

command -v uv >/dev/null 2>&1 || pip install --quiet uv
uv sync --locked --no-dev --python-preference system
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
