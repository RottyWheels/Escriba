"""Teste smoke: a aplicação sobe, fala com o PostgreSQL e serve as páginas públicas."""

import pytest
from django.db import connection
from django.test import Client

pytestmark = pytest.mark.django_db


def test_banco_e_postgresql():
    # SQLite não é usado nem nos testes (ADR 0014).
    assert connection.vendor == "postgresql"
    assert connection.pg_version >= 180000


def test_healthz_responde_ok(client):
    resposta = client.get("/healthz")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}
    assert "no-cache" in resposta["Cache-Control"]


def test_healthz_avisa_quando_o_banco_cai(client, monkeypatch):
    from escriba.nucleo import views

    class CursorQuebrado:
        def __enter__(self):
            raise RuntimeError("banco fora do ar")

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(views.connection, "cursor", lambda: CursorQuebrado())
    resposta = client.get("/healthz")
    assert resposta.status_code == 503


def test_pagina_inicial_acessivel(client):
    resposta = client.get("/")
    assert resposta.status_code == 200
    html = resposta.content.decode()
    assert '<html lang="pt-BR">' in html
    assert 'href="#conteudo"' in html
    assert '<main id="conteudo"' in html


def test_pagina_inicial_mostra_uma_redacao_corrigida(client):
    """A folha de exemplo diz o tipo de cada marcação por extenso, não só pela cor (ADR 0073)."""
    html = client.get("/").content.decode()
    assert html.count("<h1") == 1
    assert "Redações corrigidas trecho por trecho" in html
    assert 'aria-label="Exemplo de redação corrigida"' in html
    for tipo in ("Ortografia", "Gramática", "Repetição", "Argumentação"):
        assert f"({tipo})" in html


def test_csp_bloqueia(client):
    resposta = client.get("/")
    politica = resposta["Content-Security-Policy"]
    assert "script-src 'self'" in politica
    assert "object-src 'none'" in politica
    assert "Content-Security-Policy-Report-Only" not in resposta.headers


def test_paginas_publicas_so_aceitam_get(client):
    assert client.post("/").status_code == 405


def test_pagina_nao_encontrada_em_portugues(client):
    """O 404 usa o layout do Escriba, em português, sem dizer se o objeto existe."""
    resposta = client.get("/nao-existe/")
    assert resposta.status_code == 404
    assert 'lang="pt-BR"' in resposta.text
    assert "Página não encontrada" in resposta.text


def test_erro_interno_em_portugues(monkeypatch):
    """O 500 usa o layout do Escriba, sem menu e sem revelar o erro."""
    from escriba.nucleo import views

    def quebrar(*args, **kwargs):
        raise RuntimeError("detalhe interno")

    monkeypatch.setattr(views, "render", quebrar)
    resposta = Client(raise_request_exception=False).get("/")
    assert resposta.status_code == 500
    assert 'lang="pt-BR"' in resposta.text
    assert "Algo deu errado" in resposta.text
    assert 'href="/"' in resposta.text
    assert "<nav" not in resposta.text
    assert "detalhe interno" not in resposta.text
    assert "Content-Security-Policy" in resposta.headers
