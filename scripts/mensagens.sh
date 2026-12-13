#!/bin/sh
# Catálogo de mensagens do Escriba (ADR 0025): gera o .po pt_BR a partir do código.
# Rode depois de mudar um texto para o usuário e faça commit do .po junto.
#   docker compose run --rm web sh scripts/mensagens.sh
# O CI roda o mesmo comando e falha se o .po do commit estiver desatualizado.
set -e
python manage.py makemessages --locale pt_BR --no-location --no-wrap --no-obsolete \
    --ignore "node_modules" --ignore "tests" --ignore "src/escriba/templates/design"
