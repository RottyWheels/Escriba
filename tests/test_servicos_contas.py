"""Serviços de contas: regras de negócio e eventos de auditoria (ADR 0007, 0018 e 0020)."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session

from escriba.contas import servicos
from escriba.contas.models import Turma
from escriba.contas.servicos import ErroDeRegra
from escriba.nucleo import servicos as nucleo
from escriba.nucleo.models import EventoAuditoria

from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_professor,
    criar_turma,
)
from .regras import erro_de_regra

pytestmark = pytest.mark.django_db
Usuario = get_user_model()


def _eventos():
    return list(
        EventoAuditoria.objects.order_by("id").values_list("tipo", "ator_id", "alvo_id", "dados")
    )


def _abrir_sessao(usuario):
    sessao = SessionStore()
    sessao["_auth_user_id"] = str(usuario.pk)
    sessao.create()
    return sessao.session_key


# ------------------------------------------------------------- sessões
def test_encerrar_sessoes_apaga_so_as_do_usuario():
    ana, beto = criar_aluno(), criar_aluno()
    _abrir_sessao(ana)
    _abrir_sessao(ana)
    chave_beto = _abrir_sessao(beto)
    assert servicos.encerrar_sessoes(ana) == 2
    assert list(Session.objects.values_list("session_key", flat=True)) == [chave_beto]


# ------------------------------------------------ aprovação de professor
def test_aprovar_professor():
    admin, professor = criar_administrador(), criar_professor(aprovado=False)
    servicos.aprovar_professor(admin, professor)
    professor.refresh_from_db()
    assert professor.professor_aprovado_em is not None
    assert _eventos() == [("professor_aprovado", admin.pk, professor.pk, {})]
    with pytest.raises(ErroDeRegra):
        servicos.aprovar_professor(admin, professor)


def test_recusar_professor_desativa_e_encerra_sessoes():
    admin, professor = criar_administrador(), criar_professor(aprovado=False)
    _abrir_sessao(professor)
    servicos.recusar_professor(admin, professor)
    professor.refresh_from_db()
    assert not professor.is_active
    assert professor.professor_aprovado_em is None
    assert not Session.objects.exists()
    assert _eventos() == [("professor_recusado", admin.pk, professor.pk, {})]
    with pytest.raises(ErroDeRegra):
        servicos.recusar_professor(admin, professor)


def test_so_admin_decide_professor():
    with pytest.raises(ErroDeRegra):
        servicos.aprovar_professor(criar_professor(), criar_professor(aprovado=False))


# ------------------------------------------------------ entrada na turma
def test_pedir_entrada_fica_pendente_e_e_auditado():
    turma = criar_turma()
    aluno = criar_aluno()
    assert servicos.pedir_entrada(aluno, f" {turma.codigo.lower()} ") == turma
    aluno.refresh_from_db()
    assert aluno.turma == turma
    assert aluno.entrada_pendente
    assert _eventos() == [("aluno_turma_solicitada", aluno.pk, aluno.pk, {"turma_id": turma.pk})]


def test_pedir_entrada_com_codigo_invalido_ou_turma_arquivada():
    aluno = criar_aluno()
    arquivada = criar_turma(arquivada=True)
    for codigo in ("NAOEXISTE", arquivada.codigo):
        with erro_de_regra("codigo_de_turma_invalido"):
            servicos.pedir_entrada(aluno, codigo)
    assert not EventoAuditoria.objects.exists()


def test_aluno_com_turma_ativa_nao_troca_sozinho():
    aluno = criar_aluno(criar_turma(), aprovado=False)
    with pytest.raises(ErroDeRegra, match="administrador"):
        servicos.pedir_entrada(aluno, criar_turma().codigo)


def test_aluno_troca_quando_a_turma_atual_e_arquivada():
    antiga = criar_turma()
    aluno = criar_aluno(antiga)
    servicos.arquivar_turma(antiga.professor, antiga)
    nova = criar_turma()
    servicos.pedir_entrada(aluno, nova.codigo)
    aluno.refresh_from_db()
    assert aluno.turma == nova
    assert aluno.entrada_pendente
    assert _eventos() == [
        (
            "aluno_turma_alterada",
            aluno.pk,
            aluno.pk,
            {"turma_anterior_id": antiga.pk, "turma_nova_id": nova.pk},
        ),
        ("aluno_turma_solicitada", aluno.pk, aluno.pk, {"turma_id": nova.pk}),
    ]


def test_professor_aprova_entrada():
    turma = criar_turma()
    aluno = criar_aluno(turma, aprovado=False)
    servicos.aprovar_entrada(turma.professor, turma, aluno)
    aluno.refresh_from_db()
    assert aluno.turma_aprovada_em is not None
    assert _eventos() == [
        ("aluno_turma_aprovada", turma.professor.pk, aluno.pk, {"turma_id": turma.pk})
    ]
    with erro_de_regra("entrada_ja_aprovada"):
        servicos.aprovar_entrada(turma.professor, turma, aluno)


def test_recusa_zera_a_turma():
    turma = criar_turma()
    aluno = criar_aluno(turma, aprovado=False)
    servicos.recusar_entrada(turma.professor, turma, aluno)
    aluno.refresh_from_db()
    assert aluno.turma is None
    assert aluno.turma_aprovada_em is None
    assert _eventos() == [
        ("aluno_turma_recusada", turma.professor.pk, aluno.pk, {"turma_id": turma.pk})
    ]


def test_recusar_aluno_aprovado_exige_remover():
    turma = criar_turma()
    aluno = criar_aluno(turma)
    with erro_de_regra("entrada_ja_aprovada"):
        servicos.recusar_entrada(turma.professor, turma, aluno)
    servicos.remover_aluno(turma.professor, turma, aluno)
    aluno.refresh_from_db()
    assert aluno.turma is None
    assert _eventos()[-1][0] == "aluno_turma_removida"


def test_remover_aluno_pendente_exige_recusar():
    turma = criar_turma()
    aluno = criar_aluno(turma, aprovado=False)
    with erro_de_regra("entrada_pendente"):
        servicos.remover_aluno(turma.professor, turma, aluno)


def test_outro_professor_nao_decide_entrada():
    turma = criar_turma()
    aluno = criar_aluno(turma, aprovado=False)
    with pytest.raises(ErroDeRegra):
        servicos.aprovar_entrada(criar_professor(), turma, aluno)


def test_aprovar_em_turma_arquivada_e_recusado():
    turma = criar_turma()
    aluno = criar_aluno(turma, aprovado=False)
    Turma.objects.filter(pk=turma.pk).update(arquivada_em="2026-01-01T00:00Z")
    turma.refresh_from_db()
    with pytest.raises(ErroDeRegra, match="arquivada"):
        servicos.aprovar_entrada(turma.professor, turma, aluno)


# ----------------------------------------------------------------- turmas
def test_arquivar_recusa_pedidos_pendentes_e_mantem_aprovados():
    turma = criar_turma()
    aprovado = criar_aluno(turma)
    pendente = criar_aluno(turma, aprovado=False)
    servicos.arquivar_turma(turma.professor, turma)
    turma.refresh_from_db()
    aprovado.refresh_from_db()
    pendente.refresh_from_db()
    assert turma.arquivada
    assert aprovado.turma == turma
    assert pendente.turma is None
    assert _eventos() == [
        ("aluno_turma_recusada", turma.professor.pk, pendente.pk, {"turma_id": turma.pk})
    ]
    with erro_de_regra("turma_arquivada"):
        servicos.arquivar_turma(turma.professor, turma)


def test_excluir_turma_so_sem_alunos():
    turma = criar_turma()
    criar_aluno(turma, aprovado=False)
    with pytest.raises(ErroDeRegra, match="Arquive"):
        servicos.excluir_turma(turma)
    vazia = criar_turma()
    servicos.excluir_turma(vazia)
    assert not Turma.objects.filter(pk=vazia.pk).exists()


# ------------------------------------------------ troca pelo administrador
def test_admin_altera_turma_e_a_nova_precisa_de_aprovacao():
    admin = criar_administrador()
    antiga, nova = criar_turma(), criar_turma()
    aluno = criar_aluno(antiga)
    servicos.alterar_turma_do_aluno(admin, aluno, nova)
    aluno.refresh_from_db()
    assert aluno.turma == nova
    assert aluno.entrada_pendente
    assert _eventos() == [
        (
            "aluno_turma_alterada",
            admin.pk,
            aluno.pk,
            {"turma_anterior_id": antiga.pk, "turma_nova_id": nova.pk},
        )
    ]


def test_admin_nao_altera_para_turma_arquivada_ou_igual():
    admin = criar_administrador()
    turma = criar_turma()
    aluno = criar_aluno(turma)
    with pytest.raises(ErroDeRegra, match="arquivada"):
        servicos.alterar_turma_do_aluno(admin, aluno, criar_turma(arquivada=True))
    with pytest.raises(ErroDeRegra, match="já está"):
        servicos.alterar_turma_do_aluno(admin, aluno, turma)
    with pytest.raises(ErroDeRegra, match="Só o administrador"):
        servicos.alterar_turma_do_aluno(criar_professor(), aluno, criar_turma())


# ------------------------------------------------------ exclusão de conta
def test_excluir_aluno_apaga_a_conta_e_chama_os_ganchos(monkeypatch):
    monkeypatch.setattr(nucleo, "_GANCHOS_EXCLUSAO", [])
    chamados = []
    nucleo.registrar_gancho_exclusao(chamados.append)
    aluno = criar_aluno(criar_turma())
    _abrir_sessao(aluno)
    pk = aluno.pk
    servicos.excluir_conta(aluno)
    assert not Usuario.objects.filter(pk=pk).exists()
    assert chamados == [pk]
    assert not Session.objects.exists()
    assert _eventos() == [("conta_excluida", pk, pk, {})]


def test_excluir_professor_anonimiza_e_arquiva_as_turmas():
    professor = criar_professor(matricula="123456")
    turma = criar_turma(professor)
    pendente = criar_aluno(turma, aprovado=False)
    servicos.excluir_conta(professor)
    professor.refresh_from_db()
    turma.refresh_from_db()
    pendente.refresh_from_db()
    assert professor.email == f"anonimo-{professor.pk}@anonimo.invalid"
    assert professor.nome == "Conta excluída"
    assert professor.matricula is None
    assert not professor.is_active
    assert not professor.has_usable_password()
    assert turma.professor == professor
    assert turma.arquivada
    assert pendente.turma is None
    tipos = [tipo for tipo, *_ in _eventos()]
    assert tipos == ["conta_excluida", "aluno_turma_recusada"]


def test_administrador_nao_exclui_a_propria_conta():
    with pytest.raises(ErroDeRegra):
        servicos.excluir_conta(criar_administrador())


# ------------------------------------------- interface para os outros módulos
def test_turma_aprovada_id():
    turma = criar_turma()
    assert servicos.turma_aprovada_id(criar_aluno(turma)) == turma.pk
    assert servicos.turma_aprovada_id(criar_aluno(turma, aprovado=False)) is None
    assert servicos.turma_aprovada_id(criar_aluno()) is None
    assert servicos.turma_aprovada_id(turma.professor) is None


def test_turmas_ativas_do_professor():
    professor = criar_professor()
    ativa = criar_turma(professor)
    criar_turma(professor, arquivada=True)
    criar_turma()
    assert list(servicos.turmas_ativas_do_professor(professor)) == [ativa]
    assert not servicos.turmas_ativas_do_professor(criar_professor(aprovado=False)).exists()
    assert not servicos.turmas_ativas_do_professor(criar_administrador()).exists()


# ------------------------------------------------- email da decisão (professor)
@pytest.mark.parametrize(
    ("servico", "trecho"),
    [
        (servicos.aprovar_professor, "foi aprovado"),
        (servicos.recusar_professor, "não foi aprovado"),
    ],
)
def test_professor_recebe_a_decisao_por_email(
    servico, trecho, mailoutbox, django_capture_on_commit_callbacks
):
    professor = criar_professor(aprovado=False, nome="Paula")
    with django_capture_on_commit_callbacks(execute=True):
        servico(criar_administrador(), professor)
    [email] = mailoutbox
    assert email.to == [professor.email]
    assert trecho in email.subject
    assert "Paula" in email.body
    html, tipo = email.alternatives[0]
    assert tipo == "text/html"
    assert "Paula" in html


def test_falha_no_email_nao_desfaz_a_aprovacao(
    monkeypatch, caplog, django_capture_on_commit_callbacks
):
    def falhar(*args, **kwargs):
        raise OSError("sem servidor de email")

    monkeypatch.setattr(servicos, "enviar_email", falhar)
    professor = criar_professor(aprovado=False)
    with django_capture_on_commit_callbacks(execute=True):
        servicos.aprovar_professor(criar_administrador(), professor)
    professor.refresh_from_db()
    assert professor.professor_aprovado_em is not None
    assert professor.email not in caplog.text
