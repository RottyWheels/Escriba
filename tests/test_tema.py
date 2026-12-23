"""Tema claro, escuro ou automático (ADR 0062)."""

import re
from pathlib import Path

import pytest
from django.urls import reverse

from .fabricas import criar_aluno, criar_professor, criar_turma

CSS = Path(__file__).resolve().parent.parent / "src/escriba/static_src/css/app.css"


def test_os_dois_blocos_do_tema_escuro_sao_iguais():
    css = CSS.read_text(encoding="utf-8")
    seletores = (':root:not([data-tema="claro"])', ':root[data-tema="escuro"]')
    blocos = [
        re.findall(re.escape(seletor) + r"(?: body)? \{(.*?)\}\n", css, re.S)
        for seletor in seletores
    ]
    automatico, escolhido = [[" ".join(corpo.split()) for corpo in b] for b in blocos]
    assert len(automatico) == 2
    assert automatico == escolhido


def test_toda_cor_tem_valor_escuro():
    css = CSS.read_text(encoding="utf-8")
    tema = css[css.index("@theme {") : css.index("@layer base {")]
    escuro = css[css.index("tema-escuro:escolhido") : css.index("@layer components {")]
    claras = set(re.findall(r"(--color-[\w-]+):", tema))
    assert claras
    assert claras == set(re.findall(r"(--color-[\w-]+):", escuro))


@pytest.mark.django_db
@pytest.mark.parametrize("escolha", ["claro", "escuro"])
def test_escolha_fica_em_cookie_e_vale_nas_paginas(client, escolha):
    voltar = reverse("contas:termos")
    resposta = client.post(reverse("nucleo:tema"), {"tema": escolha, "voltar": voltar})

    assert resposta.status_code == 302
    assert resposta.url == voltar
    cookie = resposta.cookies["tema"]
    assert cookie.value == escolha
    assert cookie["samesite"] == "Lax"
    assert f'data-tema="{escolha}"' in client.get(voltar).content.decode()


@pytest.mark.django_db
def test_automatico_apaga_o_cookie(client):
    client.cookies["tema"] = "escuro"
    resposta = client.post(reverse("nucleo:tema"), {"tema": ""})

    assert resposta.cookies["tema"]["max-age"] == 0
    assert "data-tema" not in client.get(reverse("contas:termos")).content.decode()


@pytest.mark.django_db
def test_cookie_desconhecido_vale_como_automatico(client):
    client.cookies["tema"] = 'x" onload="y'
    pagina = client.get(reverse("contas:termos")).content.decode()

    assert "data-tema" not in pagina
    assert "onload" not in pagina


@pytest.mark.django_db
def test_nao_redireciona_para_fora_do_site(client):
    resposta = client.post(
        reverse("nucleo:tema"), {"tema": "claro", "voltar": "https://exemplo.invalid/"}
    )
    assert resposta.url == "/"


@pytest.mark.django_db
def test_so_por_post(client):
    assert client.get(reverse("nucleo:tema")).status_code == 405


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fabrica", [criar_professor, lambda: criar_aluno(criar_turma())], ids=["professor", "aluno"]
)
def test_minha_conta_mostra_a_escolha_atual(client, fabrica):
    # O professor sem MFA também troca o tema: a rota está entre as livres.
    client.force_login(fabrica())
    client.post(reverse("nucleo:tema"), {"tema": "escuro"})
    pagina = client.get(reverse("contas:termos")).content.decode()

    assert re.search(r'value="escuro" aria-pressed="true"', pagina)
    assert re.search(r'value="claro" aria-pressed="false"', pagina)
