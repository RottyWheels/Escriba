"""O que cada perfil vê na barra e em "Minha conta" (ADR 0034)."""

import re

import pytest
from django.urls import reverse

from .fabricas import ativar_mfa, criar_administrador, criar_aluno, criar_professor, criar_turma

pytestmark = pytest.mark.django_db


def _menu(client, usuario):
    client.force_login(usuario)
    pagina = client.get(reverse("contas:termos")).content.decode()
    nav = re.search(r"<nav .*?</nav>", pagina, re.S).group(0)
    barra = nav.split('<li class="navegacao__conta">')[0]
    conta = re.search(r'<ul class="menu-conta__itens">(.*?)</ul>', nav, re.S).group(1)
    rotulos = r"<(?:a|button)\b[^>]*>([^<]+)</(?:a|button)>"
    # Os botões de tema (ADR 0062) são um grupo à parte dentro da lista.
    conta = re.sub(r"<fieldset>.*?</fieldset>", "", conta, flags=re.S)
    return re.findall(rotulos, barra)[1:], re.findall(rotulos, conta), pagina


@pytest.mark.parametrize(
    ("fabrica", "barra", "conta"),
    [
        (
            criar_professor,
            ["Turmas", "Atividades", "Redações", "Notas", "Avisos"],
            ["Painel", "Senha", "Verificação em duas etapas", "Sair"],
        ),
        (
            lambda: criar_aluno(criar_turma()),
            ["Atividades", "Redações", "Evolução", "Avisos"],
            ["Painel", "Senha", "Sair"],
        ),
        (
            criar_administrador,
            ["Painel", "Avisos"],
            ["Senha", "Verificação em duas etapas", "Sair"],
        ),
    ],
    ids=["professor", "aluno", "administrador"],
)
def test_itens_do_menu_por_perfil(client, fabrica, barra, conta):
    usuario = fabrica()
    if usuario.perfil != "aluno":
        ativar_mfa(usuario)
    assert _menu(client, usuario)[:2] == (barra, conta)


def test_logo_leva_ao_painel_de_quem_entrou(client):
    pagina = _menu(client, criar_aluno(criar_turma()))[2]
    assert f'<a href="{reverse("contas:painel")}" class="topo__marca">' in pagina


@pytest.mark.parametrize(
    "rota", ["contas:termos", "contas:privacidade", "contas:seguranca_e_riscos"]
)
def test_indice_das_paginas_legais_aponta_para_secoes(client, rota):
    pagina = client.get(reverse(rota)).content.decode()
    ancoras = re.findall(r'href="#([a-z-]+)"', pagina)
    secoes = re.findall(r'<section id="([a-z-]+)"', pagina)
    assert secoes
    assert [a for a in ancoras if a != "conteudo"] == secoes
    assert f'href="{reverse(rota)}" aria-current="page"' in pagina
