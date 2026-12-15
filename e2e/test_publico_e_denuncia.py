"""Páginas públicas, denúncia sem conta e resposta pelo administrador (ADR 0020, RF36 e RF37)."""

import re
from datetime import timedelta

import pytest
from django.utils import timezone
from playwright.sync_api import expect
from tests.fabricas import SENHA, criar_administrador, criar_aluno

from escriba.denuncias import servicos as denuncias
from escriba.denuncias.models import Denuncia

from .conftest import criar_com_totp, entrar, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)

ANONIMO = {"nome": "Outra Pessoa", "email": "outra@exemplo.com"}


def test_paginas_publicas_e_denuncia_sem_conta(site, mailoutbox):
    page = site.page
    admin, segredo = criar_com_totp(criar_administrador)

    site("/")
    verificar_acessibilidade(page, "página inicial")
    rodape = page.get_by_role("contentinfo")
    for nome, titulo in [
        ("Termos de uso", "Termos de uso"),
        ("Privacidade", "Política de privacidade"),
        ("Segurança e riscos", "Segurança e riscos"),
    ]:
        rodape.get_by_role("link", name=nome).click()
        expect(page.get_by_role("heading", level=1, name=titulo)).to_be_visible()
        expect(page.get_by_text("Rascunho para revisão")).to_be_visible()
        verificar_acessibilidade(page, nome)

    # Denúncia de um responsável, sem conta, só pelo teclado
    rodape.get_by_role("link", name="Denúncia e contato").click()
    verificar_acessibilidade(page, "denúncia e contato")
    page.get_by_role("radio", name=re.compile("exclusão", re.I)).focus()
    page.keyboard.press("Space")
    page.keyboard.press("Tab")
    expect(page.get_by_label("O que aconteceu?")).to_be_focused()
    page.keyboard.type("Quero excluir a conta do meu filho, Pedro, do 1º B.")
    page.keyboard.press("Tab")
    page.keyboard.type("Maria Responsável")
    page.keyboard.press("Tab")
    page.keyboard.type("maria@exemplo.com")
    page.keyboard.press("Tab")
    expect(page.get_by_role("button", name="Enviar")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_role("status")).to_contain_text("protocolo", ignore_case=True)
    denuncia = Denuncia.objects.get()
    assert denuncia.nome == "Maria Responsável"
    assert denuncia.tipo == "exclusao_da_conta"
    expect(page.get_by_role("status")).to_contain_text(denuncia.protocolo)
    verificar_acessibilidade(page, "denúncia enviada")

    # Uma denúncia antiga, sem resposta, aparece antes e destacada em texto (ADR 0026)
    antiga = denuncias.registrar(None, tipo="outro", texto="Sem resposta.", **ANONIMO)
    Denuncia.objects.filter(pk=antiga.pk).update(criado_em=timezone.now() - timedelta(days=20))

    # O administrador responde pela fila; a resposta vai por email
    entrar(site, admin.email, SENHA, segredo)
    page.get_by_role("link", name="Denúncias e pedidos").click()
    linhas = page.get_by_role("row")
    expect(linhas.nth(1)).to_contain_text(antiga.protocolo)
    expect(linhas.nth(1)).to_contain_text("Vencido há 5 dias")
    expect(linhas.nth(2)).to_contain_text(denuncia.protocolo)
    verificar_acessibilidade(page, "fila de denúncias")
    page.get_by_role("link", name=denuncia.protocolo).click()
    expect(page.get_by_text("maria@exemplo.com")).to_be_visible()
    verificar_acessibilidade(page, "denúncia para o administrador")
    page.get_by_role("button", name="Marcar como em análise").click()
    page.get_by_role("textbox", name="Resposta").fill("A conta foi excluída hoje.")
    page.get_by_role("button", name="Responder e encerrar").click()
    expect(page.get_by_text("A conta foi excluída hoje.")).to_be_visible()
    verificar_acessibilidade(page, "denúncia respondida")
    assert mailoutbox[-1].to == ["maria@exemplo.com"]
    assert denuncia.protocolo in mailoutbox[-1].subject

    # Atender um pedido de dados: reautenticar, procurar a conta e ver as opções (RF36)
    aluno = criar_aluno(email="pedro@exemplo.edu.br")
    site("/administracao/dados/")
    page.get_by_label("Senha:").fill(SENHA)
    page.get_by_role("button", name="Confirmar").click()
    verificar_acessibilidade(page, "procurar conta")
    page.get_by_label("Email, matrícula ou SIAPE da conta").fill(aluno.email)
    page.get_by_role("button", name="Procurar").click()
    expect(page.get_by_role("button", name="Baixar os dados")).to_be_visible()
    verificar_acessibilidade(page, "dados da conta")
    with page.expect_download() as baixado:
        page.get_by_role("button", name="Baixar os dados").click()
    assert baixado.value.suggested_filename == f"dados-da-conta-{aluno.pk}.zip"
