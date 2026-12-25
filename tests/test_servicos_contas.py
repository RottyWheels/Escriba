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
    vincular,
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
def _vinculos(aluno) -> dict[int, bool]:
    """Turma -> aprovado ou não."""
    return {
        turma: data is not None
        for turma, data in aluno.vinculos.values_list("turma_id", "aprovada_em")
    }


def test_pedir_entrada_fica_pendente_e_e_auditado():
    turma = criar_turma()
    aluno = criar_aluno()
    assert servicos.pedir_entrada(aluno, f" {turma.codigo.lower()} ") == turma
    assert _vinculos(aluno) == {turma.pk: False}
    assert _eventos() == [("aluno_turma_solicitada", aluno.pk, aluno.pk, {"turma_id": turma.pk})]


def test_pedir_entrada_com_codigo_invalido_ou_turma_arquivada():
    aluno = criar_aluno()
    arquivada = criar_turma(arquivada=True)
    for codigo in ("NAOEXISTE", arquivada.codigo):
        with erro_de_regra("codigo_de_turma_invalido"):
            servicos.pedir_entrada(aluno, codigo)
    assert not EventoAuditoria.objects.exists()


def test_aluno_pede_outra_turma_sem_sair_da_primeira():
    primeira, segunda = criar_turma(), criar_turma()
    aluno = criar_aluno(primeira)
    servicos.pedir_entrada(aluno, segunda.codigo)
    assert _vinculos(aluno) == {primeira.pk: True, segunda.pk: False}
    assert _eventos() == [("aluno_turma_solicitada", aluno.pk, aluno.pk, {"turma_id": segunda.pk})]


def test_nao_pede_a_mesma_turma_duas_vezes():
    aprovada, pendente = criar_turma(), criar_turma()
    aluno = criar_aluno(aprovada)
    vincular(aluno, pendente, aprovado=False)
    with erro_de_regra("aluno_ja_na_turma"):
        servicos.pedir_entrada(aluno, aprovada.codigo)
    with erro_de_regra("entrada_ja_pedida"):
        servicos.pedir_entrada(aluno, pendente.codigo)
    with erro_de_regra("sem_permissao"):
        servicos.pedir_entrada(criar_professor(), aprovada.codigo)


def test_aprovacao_vale_so_para_a_turma_que_aprovou():
    primeira, segunda = criar_turma(), criar_turma()
    aluno = criar_aluno(primeira, aprovado=False)
    vincular(aluno, segunda, aprovado=False)
    servicos.aprovar_entrada(primeira.professor, primeira, aluno)
    assert _vinculos(aluno) == {primeira.pk: True, segunda.pk: False}
    with pytest.raises(ErroDeRegra):
        servicos.aprovar_entrada(primeira.professor, segunda, aluno)


def test_remover_de_uma_turma_nao_tira_das_outras():
    primeira, segunda = criar_turma(), criar_turma()
    aluno = criar_aluno(primeira)
    vincular(aluno, segunda)
    servicos.remover_aluno(primeira.professor, primeira, aluno)
    assert _vinculos(aluno) == {segunda.pk: True}


def test_professor_aprova_entrada():
    turma = criar_turma()
    aluno = criar_aluno(turma, aprovado=False)
    servicos.aprovar_entrada(turma.professor, turma, aluno)
    assert _vinculos(aluno) == {turma.pk: True}
    assert _eventos() == [
        ("aluno_turma_aprovada", turma.professor.pk, aluno.pk, {"turma_id": turma.pk})
    ]
    with erro_de_regra("entrada_ja_aprovada"):
        servicos.aprovar_entrada(turma.professor, turma, aluno)


def test_recusa_apaga_o_pedido():
    turma = criar_turma()
    aluno = criar_aluno(turma, aprovado=False)
    servicos.recusar_entrada(turma.professor, turma, aluno)
    assert _vinculos(aluno) == {}
    assert _eventos() == [
        ("aluno_turma_recusada", turma.professor.pk, aluno.pk, {"turma_id": turma.pk})
    ]


def test_recusar_aluno_aprovado_exige_remover():
    turma = criar_turma()
    aluno = criar_aluno(turma)
    with erro_de_regra("entrada_ja_aprovada"):
        servicos.recusar_entrada(turma.professor, turma, aluno)
    servicos.remover_aluno(turma.professor, turma, aluno)
    assert _vinculos(aluno) == {}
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
    assert turma.arquivada
    assert _vinculos(aprovado) == {turma.pk: True}
    assert _vinculos(pendente) == {}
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


# ------------------------------------------------ turmas pelo administrador
def test_admin_inclui_em_outra_turma_e_ela_precisa_de_aprovacao():
    admin = criar_administrador()
    antiga, nova = criar_turma(), criar_turma()
    aluno = criar_aluno(antiga)
    servicos.incluir_aluno_na_turma(admin, aluno, nova)
    assert _vinculos(aluno) == {antiga.pk: True, nova.pk: False}
    assert _eventos() == [("aluno_turma_solicitada", admin.pk, aluno.pk, {"turma_id": nova.pk})]


def test_admin_retira_de_uma_turma():
    admin = criar_administrador()
    fica, sai = criar_turma(), criar_turma()
    aluno = criar_aluno(fica)
    vincular(aluno, sai, aprovado=False)
    servicos.retirar_aluno_da_turma(admin, aluno, sai)
    assert _vinculos(aluno) == {fica.pk: True}
    assert _eventos() == [("aluno_turma_removida", admin.pk, aluno.pk, {"turma_id": sai.pk})]
    with erro_de_regra("entrada_inexistente"):
        servicos.retirar_aluno_da_turma(admin, aluno, sai)


def test_admin_nao_inclui_em_turma_arquivada_ou_repetida():
    admin = criar_administrador()
    turma = criar_turma()
    aluno = criar_aluno(turma)
    with pytest.raises(ErroDeRegra, match="arquivada"):
        servicos.incluir_aluno_na_turma(admin, aluno, criar_turma(arquivada=True))
    with pytest.raises(ErroDeRegra, match="já está"):
        servicos.incluir_aluno_na_turma(admin, aluno, turma)
    with pytest.raises(ErroDeRegra, match="Só o administrador"):
        servicos.incluir_aluno_na_turma(criar_professor(), aluno, criar_turma())
    with pytest.raises(ErroDeRegra, match="Só o administrador"):
        servicos.retirar_aluno_da_turma(criar_professor(), aluno, turma)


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
    assert professor.email.startswith(f"anonimo-{professor.pk}-")
    assert professor.email.endswith("@anonimo.invalid")
    assert professor.nome == "Conta excluída"
    assert professor.matricula is None
    assert not professor.is_active
    assert not professor.has_usable_password()
    assert turma.professor == professor
    assert turma.arquivada
    assert _vinculos(pendente) == {}
    tipos = [tipo for tipo, *_ in _eventos()]
    assert tipos == ["conta_excluida", "aluno_turma_recusada"]


def test_administrador_nao_exclui_a_propria_conta():
    with pytest.raises(ErroDeRegra):
        servicos.excluir_conta(criar_administrador())


# ------------------------------------------- interface para os outros módulos
def test_turmas_aprovadas_ids():
    turma, outra = criar_turma(), criar_turma()
    aluno = criar_aluno(turma)
    vincular(aluno, outra, aprovado=False)
    assert list(servicos.turmas_aprovadas_ids(aluno)) == [turma.pk]
    for usuario in (criar_aluno(turma, aprovado=False), criar_aluno(), turma.professor):
        assert not servicos.turmas_aprovadas_ids(usuario).exists()


def test_turma_do_envio_prefere_a_ativa_e_depois_a_mais_antiga():
    arquivada, primeira, segunda, fora = (criar_turma() for _vez in range(4))
    aluno = criar_aluno(arquivada)
    vincular(aluno, primeira)
    vincular(aluno, segunda)
    vincular(aluno, fora, aprovado=False)
    Turma.objects.filter(pk=arquivada.pk).update(arquivada_em="2026-01-01T00:00Z")
    todas = [arquivada.pk, primeira.pk, segunda.pk, fora.pk]
    assert servicos.turma_do_envio_id(aluno, todas) == primeira.pk
    assert servicos.turma_do_envio_id(aluno, [arquivada.pk, segunda.pk]) == segunda.pk
    assert servicos.turma_do_envio_id(aluno, [arquivada.pk]) == arquivada.pk
    assert servicos.turma_do_envio_id(aluno, [fora.pk]) is None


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
