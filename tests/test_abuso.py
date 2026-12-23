"""Uso abusivo do canal de denúncia (ADR 0061): degraus, recurso, bloqueio e telas."""

from datetime import timedelta

import pytest
from django.contrib.sessions.models import Session
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from escriba.contas import servicos as contas
from escriba.contas.models import Bloqueio
from escriba.denuncias import abuso, servicos
from escriba.denuncias.models import CasoDeAbuso
from escriba.nucleo.models import Aviso, EventoAuditoria

from .fabricas import SENHA, criar_administrador, criar_aluno, criar_professor
from .regras import erro_de_regra

pytestmark = pytest.mark.django_db


def _denuncia(autor, tipo="violacao", **campos):
    return servicos.registrar(autor, tipo=tipo, texto="Ofensa.", **campos)


def _abrir(admin, autor, **campos):
    return abuso.abrir_caso(
        admin, _denuncia(autor), criterio="ofensa", motivo="Ofendeu um colega.", **campos
    )


def _envelhecer(caso, ha: timedelta):
    """Move o caso para o passado e reaplica o bloqueio."""
    CasoDeAbuso.objects.filter(pk=caso.pk).update(criado_em=timezone.now() - ha)
    caso.refresh_from_db()
    abuso._aplicar_bloqueio(caso)
    return caso


def test_degraus_advertencia_suspensao_e_encerramento():
    admin, aluno = criar_administrador(), criar_aluno()
    sancoes = [_abrir(admin, aluno).sancao for _vez in range(4)]
    assert sancoes == ["advertencia", "suspensao_7", "encerramento", "encerramento"]


def test_so_conta_os_ultimos_12_meses_e_o_que_nao_foi_anulado():
    admin, aluno = criar_administrador(), criar_aluno()
    antigo = _abrir(admin, aluno)
    _envelhecer(antigo, timedelta(days=400))
    anulado = _abrir(admin, aluno)
    assert anulado.sancao == "advertencia"
    abuso.decidir_recurso(admin, anulado, manter=False, texto="Engano.")
    assert _abrir(admin, aluno).sancao == "advertencia"


def test_abuso_grave_pula_os_degraus_e_vale_na_hora():
    admin, aluno = criar_administrador(), criar_aluno()
    with erro_de_regra("sancao_grave_invalida"):
        _abrir(admin, aluno, grave=True)
    caso = _abrir(admin, aluno, grave=True, sancao_grave="suspensao_30")
    bloqueio = contas.bloqueio_vigente(aluno)
    assert bloqueio.fim == caso.criado_em + timedelta(days=30)


def test_sancao_so_vale_depois_do_prazo_de_recurso():
    admin, aluno = criar_administrador(), criar_aluno()
    _abrir(admin, aluno)
    caso = _abrir(admin, aluno)
    assert contas.bloqueio_vigente(aluno) is None
    _envelhecer(caso, timedelta(days=11))
    assert contas.bloqueio_vigente(aluno) is not None


def test_sem_conta_so_adverte_e_nao_bloqueia():
    admin = criar_administrador()
    denuncia = _denuncia(None, nome="Ana", email="ana@exemplo.com")
    caso = abuso.abrir_caso(
        admin,
        denuncia,
        criterio="em_massa",
        motivo="Envios em massa.",
        grave=True,
        sancao_grave="encerramento",
    )
    assert (caso.sancao, caso.vigencia, caso.email) == ("advertencia", None, "ana@exemplo.com")


@pytest.mark.parametrize("tipo", ["acesso_aos_dados", "exclusao_da_conta"])
def test_pedido_sobre_dados_nunca_conta(tipo):
    admin, aluno = criar_administrador(), criar_aluno()
    with erro_de_regra("caso_nao_permitido"):
        abuso.abrir_caso(admin, _denuncia(aluno, tipo), criterio="ofensa", motivo="x")


def test_um_caso_por_denuncia_e_so_o_administrador():
    admin, aluno = criar_administrador(), criar_aluno()
    denuncia = _denuncia(aluno)
    with erro_de_regra("sem_permissao"):
        abuso.abrir_caso(aluno, denuncia, criterio="ofensa", motivo="x")
    abuso.abrir_caso(admin, denuncia, criterio="ofensa", motivo="x")
    with erro_de_regra("caso_nao_permitido"):
        abuso.abrir_caso(admin, denuncia, criterio="ofensa", motivo="x")
    with erro_de_regra("caso_nao_permitido"):
        abuso.abrir_caso(admin, _denuncia(admin), criterio="ofensa", motivo="x")


def test_aviso_por_email_sininho_e_auditoria(django_capture_on_commit_callbacks):
    admin, aluno = criar_administrador(), criar_aluno()
    with django_capture_on_commit_callbacks(execute=True):
        caso = _abrir(admin, aluno)
    (email,) = mail.outbox
    assert email.to == [aluno.email]
    for trecho in (caso.protocolo, "Advertência", "Ofendeu um colega.", "/denuncias/nova/"):
        assert trecho in email.body
    assert Aviso.objects.filter(usuario_id=aluno.pk, tipo="caso_de_abuso").count() == 1
    assert EventoAuditoria.objects.filter(tipo="caso_de_abuso_aberto", alvo_id=caso.pk).exists()


def _caso_de_suspensao(admin, aluno):
    _abrir(admin, aluno)
    return _abrir(admin, aluno)


def test_recurso_pelo_canal_segura_a_sancao_ate_a_decisao():
    admin, aluno = criar_administrador(), criar_aluno()
    caso = _caso_de_suspensao(admin, aluno)
    # Sem login, como quem está suspenso: o email e o protocolo identificam.
    recurso = servicos.registrar(
        None,
        tipo="recurso",
        texto="Não foi ofensa.",
        nome="Eu",
        email=aluno.email.upper(),
        protocolo_do_caso=f" {caso.protocolo.lower()} ",
    )
    caso.refresh_from_db()
    assert caso.recurso == recurso
    assert caso.vigencia is None
    _envelhecer(caso, timedelta(days=30))
    assert contas.bloqueio_vigente(aluno) is None
    with erro_de_regra("recurso_no_caso"):
        servicos.responder(admin, recurso, "Ok.")
    abuso.decidir_recurso(admin, caso, manter=True, texto="Mantida.")
    assert contas.bloqueio_vigente(aluno) is not None
    recurso.refresh_from_db()
    assert recurso.status == "respondida"
    with erro_de_regra("caso_decidido"):
        abuso.decidir_recurso(admin, caso, manter=False, texto="x")


def test_recurso_aceito_retira_o_bloqueio():
    admin, aluno = criar_administrador(), criar_aluno()
    caso = _abrir(admin, aluno, grave=True, sancao_grave="encerramento")
    assert contas.bloqueio_vigente(aluno).fim is None
    abuso.decidir_recurso(admin, caso, manter=False, texto="Engano.")
    assert contas.bloqueio_vigente(aluno) is None


@pytest.mark.parametrize("caso_do_erro", ["outro_email", "protocolo", "fora_do_prazo"])
def test_recurso_que_nao_confere_nao_segura_a_sancao(caso_do_erro):
    admin, aluno = criar_administrador(), criar_aluno()
    caso = _caso_de_suspensao(admin, aluno)
    if caso_do_erro == "fora_do_prazo":
        _envelhecer(caso, timedelta(days=11))
    servicos.registrar(
        None,
        tipo="recurso",
        texto="x",
        nome="Eu",
        email="outro@exemplo.com" if caso_do_erro == "outro_email" else aluno.email,
        protocolo_do_caso="AAAAAAAAAA" if caso_do_erro == "protocolo" else caso.protocolo,
    )
    caso.refresh_from_db()
    assert caso.recurso is None


def test_recurso_pede_o_protocolo():
    with erro_de_regra("sem_protocolo"):
        _denuncia(criar_aluno(), "recurso")


def test_suspenso_sai_da_sessao_e_nao_entra(client):
    admin, aluno = criar_administrador(), criar_aluno()
    client.force_login(aluno)
    caso = _caso_de_suspensao(admin, aluno)
    painel = reverse("contas:painel")
    assert client.get(painel).status_code == 200
    # O prazo passa sem ninguém mexer no caso: quem encerra a sessão é o middleware.
    Bloqueio.objects.filter(referencia=caso.pk).update(inicio=timezone.now())
    resposta = client.get(painel)
    assert (resposta.status_code, resposta["Location"]) == (302, painel)
    assert "_auth_user_id" not in client.session

    resposta = client.post(reverse("account_login"), {"login": aluno.email, "password": SENHA})
    assert resposta["Location"] == reverse("account_login")
    assert "_auth_user_id" not in client.session
    # O canal público continua aberto.
    assert client.get(reverse("denuncias:nova")).status_code == 200


def test_bloqueio_imediato_encerra_as_sessoes(client):
    admin, professor = criar_administrador(), criar_professor()
    client.force_login(professor)
    assert Session.objects.count() == 1
    _abrir(admin, professor, grave=True, sancao_grave="encerramento")
    assert Session.objects.count() == 0


def test_telas_do_administrador(client, entrar):
    admin, aluno = criar_administrador(), criar_aluno()
    denuncia = _denuncia(aluno)
    cliente = entrar(admin)
    abrir = reverse("denuncias:caso_abrir", args=[denuncia.pk])
    assert "Advertência por escrito" in cliente.get(abrir).content.decode()
    resposta = cliente.post(abrir, {"criterio": "ofensa", "motivo": "x", "grave": "on"})
    assert "Escolha a sanção" in resposta.content.decode()
    cliente.post(abrir, {"criterio": "ofensa", "motivo": "x"})
    caso = CasoDeAbuso.objects.get()
    detalhe = reverse("denuncias:caso", args=[caso.pk])
    assert caso.protocolo in cliente.get(reverse("denuncias:casos")).content.decode()
    assert cliente.post(detalhe, {"decisao": "anular", "texto": "Engano."}).status_code == 302
    assert "Sanção anulada" in cliente.get(detalhe).content.decode()


def test_exportacao_e_expurgo_dos_casos():
    admin, aluno = criar_administrador(), criar_aluno()
    caso = _abrir(admin, aluno)
    assert abuso.casos_enviados(aluno.pk)[0]["protocolo"] == caso.protocolo
    assert abuso.excluir_casos_vencidos() == 0
    _envelhecer(caso, timedelta(days=365 * 5 + 20))
    assert abuso.excluir_casos_vencidos(simular=True) == 1
    assert abuso.excluir_casos_vencidos() == 1
