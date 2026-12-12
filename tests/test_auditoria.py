"""Trilha de auditoria imutável e ganchos de exclusão do núcleo (ADR 0007 e 0018)."""

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from redawrite.nucleo import servicos
from redawrite.nucleo.models import EventoAuditoria, TipoEvento

pytestmark = pytest.mark.django_db


def _usuario(email="a@x.com"):
    return get_user_model().objects.create_user(email, "senha de teste", nome="A")


def test_registra_evento_com_ator_alvo_e_ids():
    usuario = _usuario()
    servicos.registrar_evento(
        TipoEvento.PROFESSOR_APROVADO, ator=7, alvo=usuario, dados={"turma_id": 3, "x": None}
    )
    evento = EventoAuditoria.objects.get()
    assert evento.tipo == "professor_aprovado"
    assert evento.ator_id == 7
    assert evento.alvo_tipo == "contas.usuario"
    assert evento.alvo_id == usuario.pk
    assert evento.dados == {"turma_id": 3, "x": None}
    assert evento.criado_em is not None
    assert str(evento) == f"professor_aprovado #{evento.pk}"


def test_ator_pode_ser_objeto_ou_nulo():
    usuario = _usuario()
    servicos.registrar_evento(TipoEvento.LOGIN, ator=usuario)
    servicos.registrar_evento(TipoEvento.LOGIN_FALHOU)
    assert list(EventoAuditoria.objects.order_by("id").values_list("ator_id", flat=True)) == [
        usuario.pk,
        None,
    ]


@pytest.mark.parametrize("valor", ["ana@x.com", 1.5, True, {"a": 1}])
def test_dados_aceitam_so_ids(valor):
    with pytest.raises(TypeError, match="só ids"):
        servicos.registrar_evento(TipoEvento.LOGIN, dados={"campo": valor})
    assert not EventoAuditoria.objects.exists()


def test_tipo_desconhecido_e_recusado():
    with pytest.raises(ValueError, match="hacker"):
        servicos.registrar_evento("hacker")


def test_banco_recusa_tipo_invalido():
    with pytest.raises(IntegrityError), transaction.atomic():
        EventoAuditoria.objects.bulk_create([EventoAuditoria(tipo="qualquer")])


def test_banco_recusa_alvo_sem_tipo():
    with pytest.raises(IntegrityError), transaction.atomic():
        EventoAuditoria.objects.bulk_create([EventoAuditoria(tipo="login", alvo_id=1)])


def test_gatilho_recusa_update():
    servicos.registrar_evento(TipoEvento.LOGIN, ator=1)
    with pytest.raises(IntegrityError, match="imutável"), transaction.atomic():
        EventoAuditoria.objects.update(ator_id=2)


def test_gatilho_recusa_delete():
    servicos.registrar_evento(TipoEvento.LOGIN, ator=1)
    with pytest.raises(IntegrityError, match="imutável"), transaction.atomic():
        EventoAuditoria.objects.all().delete()
    assert EventoAuditoria.objects.count() == 1


def test_ganchos_de_exclusao_rodam_em_ordem_sem_duplicar(monkeypatch):
    monkeypatch.setattr(servicos, "_GANCHOS_EXCLUSAO", [])
    chamadas = []

    @servicos.registrar_gancho_exclusao
    def primeiro(usuario_id):
        chamadas.append(("primeiro", usuario_id))

    def segundo(usuario_id):
        chamadas.append(("segundo", usuario_id))

    servicos.registrar_gancho_exclusao(segundo)
    servicos.registrar_gancho_exclusao(primeiro)
    servicos.executar_ganchos_exclusao(42)
    assert chamadas == [("primeiro", 42), ("segundo", 42)]
