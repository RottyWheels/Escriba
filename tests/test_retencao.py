"""Prazos de guarda e de resposta do ADR 0026: expurgo da auditoria, exclusão das
denúncias vencidas e o destaque do prazo de 15 dias na fila do administrador."""

from datetime import datetime, timedelta
from unittest import mock

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.urls import reverse
from django.utils import timezone

from escriba.denuncias import servicos as denuncias
from escriba.denuncias.models import Denuncia
from escriba.nucleo import servicos
from escriba.nucleo.models import EventoAuditoria, TipoEvento

from .fabricas import criar_administrador, criar_aluno

pytestmark = pytest.mark.django_db

ANONIMO = {"nome": "Maria", "email": "maria@exemplo.com"}


def _evento(tipo, *, ha: timedelta) -> EventoAuditoria:
    """Evento gravado como se fosse de `ha` atrás (a data vem do auto_now_add)."""
    with mock.patch("django.utils.timezone.now", return_value=timezone.now() - ha):
        servicos.registrar_evento(tipo)
    return EventoAuditoria.objects.order_by("-id").first()


def _tipos_restantes():
    return sorted(EventoAuditoria.objects.values_list("tipo", flat=True))


# ------------------------------------------------------------- auditoria
def test_gatilho_so_deixa_apagar_no_expurgo_e_com_mais_de_183_dias():
    antigo = _evento(TipoEvento.LOGIN, ha=timedelta(days=200))
    recente = _evento(TipoEvento.LOGIN, ha=timedelta(days=100))
    # sem a marca do expurgo, nem o antigo sai
    with pytest.raises(IntegrityError, match="imutável"), transaction.atomic():
        EventoAuditoria.objects.filter(pk=antigo.pk).delete()
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL escriba.expurgo_auditoria = 'on'")
        # com a marca, o recente continua barrado
        with pytest.raises(IntegrityError, match="imutável"), transaction.atomic():
            EventoAuditoria.objects.filter(pk=recente.pk).delete()
        # e nada é alterado, nem o antigo
        with pytest.raises(IntegrityError, match="imutável"), transaction.atomic():
            EventoAuditoria.objects.filter(pk=antigo.pk).update(ator_id=1)
        EventoAuditoria.objects.filter(pk=antigo.pk).delete()
    assert list(EventoAuditoria.objects.values_list("pk", flat=True)) == [recente.pk]


def test_a_marca_do_expurgo_vale_so_na_transacao():
    antigo = _evento(TipoEvento.LOGIN, ha=timedelta(days=400))
    servicos.expurgar_auditoria(antes_de=timezone.now() - timedelta(days=300), tipos=["nada"])
    with pytest.raises(IntegrityError, match="imutável"), transaction.atomic():
        EventoAuditoria.objects.filter(pk=antigo.pk).delete()


def test_expurgo_recusa_corte_mais_novo_que_183_dias():
    with pytest.raises(ValueError, match="6 meses"):
        servicos.expurgar_auditoria(antes_de=timezone.now() - timedelta(days=100))


def test_prazos_de_guarda_da_auditoria():
    _evento(TipoEvento.LOGIN, ha=timedelta(days=370))  # acesso com mais de 1 ano: sai
    _evento(TipoEvento.LOGIN_FALHOU, ha=timedelta(days=300))  # acesso com menos de 1 ano
    _evento(TipoEvento.NOTA_ALTERADA, ha=timedelta(days=370))  # demais: 5 anos
    _evento(TipoEvento.NOTA_ALTERADA, ha=timedelta(days=5 * 366))  # sai

    assert servicos.expurgar_auditoria_vencida(simular=True) == 2
    assert len(_tipos_restantes()) == 4

    assert servicos.expurgar_auditoria_vencida() == 2
    assert _tipos_restantes() == [
        "auditoria_expurgada",
        "auditoria_expurgada",
        "login_falhou",
        "nota_alterada",
    ]
    expurgos = EventoAuditoria.objects.filter(tipo="auditoria_expurgada")
    assert sorted(e.dados["quantidade"] for e in expurgos) == [1, 1]
    # de novo, nada a fazer e nada a registrar
    assert servicos.expurgar_auditoria_vencida() == 0
    assert EventoAuditoria.objects.count() == 4


def test_comando_de_expurgo(capsys):
    _evento(TipoEvento.LOGIN, ha=timedelta(days=400))
    call_command("expurgar_auditoria", "--dry-run")
    assert "1 evento(s) de auditoria seriam apagados." in capsys.readouterr().out
    assert EventoAuditoria.objects.count() == 1
    call_command("expurgar_auditoria")
    assert "1 evento(s) de auditoria apagados." in capsys.readouterr().out
    assert _tipos_restantes() == ["auditoria_expurgada"]


@pytest.mark.parametrize(
    ("momento", "esperado"),
    [
        (datetime(2028, 2, 29, 12), datetime(2023, 2, 28, 12)),
        (datetime(2026, 12, 13, 8), datetime(2021, 12, 13, 8)),
    ],
)
def test_anos_antes(momento, esperado):
    assert servicos.anos_antes(momento, 5) == esperado


# ------------------------------------------------------------- denúncias
def _respondida(*, ha: timedelta) -> Denuncia:
    denuncia = denuncias.registrar(None, tipo="outro", texto="Dúvida.", **ANONIMO)
    denuncias.responder(criar_administrador(), denuncia, "Respondida.")
    Denuncia.objects.filter(pk=denuncia.pk).update(respondida_em=timezone.now() - ha)
    return denuncia


def test_exclui_so_as_respondidas_ha_mais_de_5_anos(capsys):
    vencida = _respondida(ha=timedelta(days=5 * 366))
    recente = _respondida(ha=timedelta(days=4 * 365))
    aberta = denuncias.registrar(criar_aluno(), tipo="outro", texto="Aberta há muito.")
    Denuncia.objects.filter(pk=aberta.pk).update(criado_em=timezone.now() - timedelta(days=9000))

    call_command("excluir_denuncias_vencidas", "--dry-run")
    assert "1 denúncia(s) vencida(s) seriam apagadas." in capsys.readouterr().out
    assert Denuncia.objects.count() == 3

    call_command("excluir_denuncias_vencidas")
    assert "1 denúncia(s) vencida(s) apagadas." in capsys.readouterr().out
    assert set(Denuncia.objects.values_list("pk", flat=True)) == {recente.pk, aberta.pk}
    assert not Denuncia.objects.filter(pk=vencida.pk).exists()
    evento = EventoAuditoria.objects.get(tipo="denuncias_excluidas")
    assert (evento.ator_id, evento.alvo_id, evento.dados) == (None, None, {"quantidade": 1})
    # idempotente: de novo, nada sai e nada é registrado
    assert denuncias.excluir_vencidas() == 0
    assert EventoAuditoria.objects.filter(tipo="denuncias_excluidas").count() == 1


# ------------------------------------------------------- prazo na fila
def _aberta(dias: float, texto: str) -> Denuncia:
    denuncia = denuncias.registrar(None, tipo="outro", texto=texto, **ANONIMO)
    Denuncia.objects.filter(pk=denuncia.pk).update(criado_em=timezone.now() - timedelta(days=dias))
    denuncia.refresh_from_db()
    return denuncia


@pytest.mark.parametrize(
    ("dias", "situacao"),
    [
        (2, None),
        (10.5, ("perto", 5)),
        (14.5, ("perto", 1)),
        (15.2, ("vencido", 1)),
        (18.5, ("vencido", 3)),
    ],
)
def test_situacao_do_prazo(dias, situacao):
    assert _aberta(dias, "x").situacao_do_prazo == situacao


def test_respondida_nao_tem_prazo():
    assert _respondida(ha=timedelta(days=1)).situacao_do_prazo is None


def test_fila_ordena_pelo_prazo_e_destaca_em_texto(entrar):
    nova = _aberta(1, "Nova.")
    perto = _aberta(12, "Perto.")
    vencida = _aberta(20, "Vencida.")
    respondida = _respondida(ha=timedelta(days=1))
    html = entrar(criar_administrador()).get(reverse("denuncias:fila")).text
    posicoes = [html.index(d.protocolo) for d in (vencida, perto, nova, respondida)]
    assert posicoes == sorted(posicoes)
    assert "Vencido há 5 dias" in html
    assert "Vence em 3 dias" in html
    assert "Prazo de resposta" in html


def test_quem_enviou_ve_o_prazo(entrar):
    aluno = criar_aluno()
    denuncia = denuncias.registrar(aluno, tipo="outro", texto="Dúvida.")
    html = entrar(aluno).get(reverse("denuncias:detalhe", args=[denuncia.pk])).text
    assert "Prazo de resposta" in html
    assert timezone.localtime(denuncia.prazo_em).strftime("%d/%m/%Y") in html
