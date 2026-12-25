"""Reescrita da redação corrigida e comparação das versões (ADR 0051)."""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from escriba.atividades.models import Atividade
from escriba.correcao import comparacao, estatisticas
from escriba.correcao import servicos as correcao
from escriba.correcao.models import Correcao
from escriba.nucleo.models import Aviso, EventoAuditoria
from escriba.redacoes import servicos
from escriba.redacoes.models import Rascunho, Redacao, Status
from escriba.redacoes.servicos import ErroDeRegra

from . import pdfs
from .fabricas import (
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_turma,
    encerrar_prazo,
    tipo,
)

pytestmark = pytest.mark.django_db

ORIGINAL = "A cidade pararam ontem."
NOVA = "A cidade parou ontem."


@pytest.fixture
def cenario(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    professor = criar_professor()
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma], tema="Mobilidade urbana")
    aluno = criar_aluno(turma)
    redacao = servicos.enviar(aluno, atividade, texto=ORIGINAL)
    return {
        "professor": professor,
        "turma": turma,
        "atividade": atividade,
        "aluno": aluno,
        "redacao": redacao,
    }


def _corrigir(cenario, redacao, nota=120):
    encerrar_prazo(cenario["atividade"])
    redacao.refresh_from_db()
    correcao.salvar_notas(
        cenario["professor"],
        redacao,
        notas=dict.fromkeys(correcao.COMPETENCIAS, nota),
        comentario=f"Comentário da versão {redacao.versao}",
    )
    feita = correcao.concluir(cenario["professor"], redacao)
    redacao.refresh_from_db()
    return feita


def _url(nome, redacao, app="redacoes"):
    return reverse(f"{app}:{nome}", args=[redacao.pk])


def test_reescrita_cria_versao_e_preserva_a_anterior(cenario):
    original = cenario["redacao"]
    encerrar_prazo(cenario["atividade"])
    original.refresh_from_db()
    correcao.marcar_trecho(cenario["professor"], original, tipo=tipo("gramatica"), inicio=9, fim=15)
    _corrigir(cenario, original)

    nova = servicos.reescrever(cenario["aluno"], original, texto=NOVA)

    assert (nova.versao, nova.status, nova.turma_id) == (2, Status.AGUARDANDO, cenario["turma"].pk)
    original.refresh_from_db()
    assert (original.texto, original.status) == (ORIGINAL, Status.CONCLUIDA)
    feita = Correcao.objects.get(redacao=original)
    assert feita.nota_final == 600
    assert feita.marcadores.count() == 1
    assert not Correcao.objects.filter(redacao=nova).exists()
    aviso = Aviso.objects.filter(usuario_id=cenario["professor"].pk).order_by("-pk").first()
    assert aviso.texto.startswith("Reescrita nova")


def test_so_reescreve_o_que_foi_corrigido_e_o_texto_precisa_mudar(cenario):
    aluno, original = cenario["aluno"], cenario["redacao"]
    with pytest.raises(ErroDeRegra, match="Não dá para reescrever"):
        servicos.reescrever(aluno, original, texto=NOVA)
    _corrigir(cenario, original)
    with pytest.raises(ErroDeRegra, match="igual à versão anterior"):
        servicos.reescrever(aluno, original, texto=ORIGINAL)
    assert Redacao.objects.count() == 1


def test_reescrita_pode_ser_trocada_ate_a_correcao_e_gera_nova_versao_depois(cenario):
    aluno, original = cenario["aluno"], cenario["redacao"]
    _corrigir(cenario, original)
    segunda = servicos.reescrever(aluno, original, texto=NOVA)
    servicos.reescrever(aluno, original, texto="A cidade parou.")
    segunda.refresh_from_db()
    assert segunda.texto == "A cidade parou."
    assert Redacao.objects.count() == 2

    _corrigir(cenario, segunda, nota=160)
    with pytest.raises(ErroDeRegra):
        servicos.reescrever(aluno, original, texto="Outra")
    terceira = servicos.reescrever(aluno, segunda, texto="A cidade inteira parou.")
    assert terceira.versao == 3


def test_outra_pessoa_nao_reescreve_nem_quem_saiu_da_turma_ou_de_turma_arquivada(cenario):
    original = cenario["redacao"]
    _corrigir(cenario, original)
    with pytest.raises(ErroDeRegra):
        servicos.reescrever(criar_aluno(cenario["turma"]), original, texto=NOVA)

    cenario["turma"].arquivada_em = timezone.now()
    cenario["turma"].save()
    original = Redacao.objects.get(pk=original.pk)
    assert not servicos.pode_reescrever(cenario["aluno"], original)


def test_envio_dentro_do_prazo_nao_cria_reescrita(cenario):
    """Prazo estendido depois da correção: a tela antiga de envio continua recusada."""
    _corrigir(cenario, cenario["redacao"])
    Atividade.objects.filter(pk=cenario["atividade"].pk).update(
        prazo_em=timezone.now() + timedelta(days=1)
    )
    with pytest.raises(ErroDeRegra, match="já começou"):
        servicos.enviar(cenario["aluno"], cenario["atividade"], texto=NOVA)
    with pytest.raises(ErroDeRegra, match="já começou"):
        servicos.salvar_rascunho(cenario["aluno"], cenario["atividade"], NOVA)
    assert Redacao.objects.count() == 1


def test_rascunho_de_edicao_some_quando_a_correcao_comeca(cenario):
    servicos.salvar_rascunho(cenario["aluno"], cenario["atividade"], "edição não enviada")
    _corrigir(cenario, cenario["redacao"])
    assert not Rascunho.objects.exists()


def test_rascunho_da_reescrita_sobrevive_ao_expurgo_recente(cenario):
    original = cenario["redacao"]
    _corrigir(cenario, original)
    antes = timezone.now() - timedelta(days=60)
    Atividade.objects.filter(pk=cenario["atividade"].pk).update(
        inicio_em=antes - timedelta(days=1), prazo_em=antes
    )
    servicos.salvar_rascunho_da_reescrita(cenario["aluno"], original, "começo da reescrita")
    call_command("expurgar_rascunhos")
    assert Rascunho.objects.get().texto == "começo da reescrita"
    # Igual à versão anterior não é pendência.
    assert servicos.salvar_rascunho_da_reescrita(cenario["aluno"], original, ORIGINAL) is None


def test_tela_de_reescrita_grava_rascunho_e_envia(entrar, cenario):
    original = cenario["redacao"]
    _corrigir(cenario, original)
    cliente = entrar(cenario["aluno"])

    lista = cliente.get(reverse("redacoes:minhas_atividades")).content.decode()
    assert _url("reescrever", original) in lista
    resultado = cliente.get(_url("resultado", original, "correcao")).content.decode()
    assert _url("reescrever", original) in resultado

    pagina = cliente.get(_url("reescrever", original)).content.decode()
    assert f"{ORIGINAL}</textarea>" in pagina
    assert "A reescrita não tem prazo." in pagina
    assert _url("rascunho_reescrita", original) in pagina

    cliente.post(_url("rascunho_reescrita", original), {"texto": "pela metade"})
    assert "pela metade</textarea>" in cliente.get(_url("reescrever", original)).content.decode()
    cliente.post(_url("descartar_rascunho_reescrita", original))
    assert not Rascunho.objects.exists()

    resposta = cliente.post(_url("reescrever", original), {"formato": "texto", "texto": NOVA})
    nova = Redacao.objects.get(versao=2)
    assert resposta["Location"] == _url("detalhe", nova)
    detalhe = cliente.get(_url("detalhe", nova)).content.decode()
    assert "Comparar com a versão anterior" in detalhe
    assert "Editar reescrita" in detalhe
    assert _url("enviar", cenario["atividade"]) not in detalhe


def test_comparacao_mostra_as_duas_versoes_e_esconde_correcao_nao_concluida(entrar, cenario):
    original = cenario["redacao"]
    _corrigir(cenario, original)
    nova = servicos.reescrever(cenario["aluno"], original, texto=NOVA)
    correcao.salvar_notas(
        cenario["professor"],
        nova,
        notas=dict.fromkeys(correcao.COMPETENCIAS, 160),
        comentario="Ainda em rascunho",
    )

    aluno = entrar(cenario["aluno"]).get(_url("comparar", nova, "correcao")).content.decode()
    assert "<del>" in aluno
    assert "<ins>" in aluno
    assert "Comentário da versão 1" in aluno
    assert "Ainda em rascunho" not in aluno

    nova.refresh_from_db()
    correcao.concluir(cenario["professor"], nova)
    aluno = entrar(cenario["aluno"]).get(_url("comparar", nova, "correcao")).content.decode()
    assert "Ainda em rascunho" in aluno
    assert "▲ Subiu 200" in aluno

    professor = entrar(cenario["professor"])
    antes = EventoAuditoria.objects.filter(tipo="redacao_acessada").count()
    assert professor.get(_url("comparar", nova, "correcao")).status_code == 200
    assert EventoAuditoria.objects.filter(tipo="redacao_acessada").count() == antes + 2
    assert professor.get(_url("comparar", original, "correcao")).status_code == 404


def test_paineis_contam_so_a_primeira_versao(cenario):
    original = cenario["redacao"]
    _corrigir(cenario, original, nota=120)
    nova = servicos.reescrever(cenario["aluno"], original, texto=NOVA)
    painel = estatisticas.painel(cenario["professor"], estatisticas.Filtro(), [cenario["turma"]])
    assert (painel["turmas"][0]["aguardando"], painel["resumo"]["quantidade"]) == (0, 1)

    _corrigir(cenario, nova, nota=200)
    painel = estatisticas.painel(cenario["professor"], estatisticas.Filtro(), [cenario["turma"]])
    assert (painel["resumo"]["quantidade"], painel["resumo"]["media"]) == (1, 600)
    evolucao = estatisticas.evolucao_do_aluno(cenario["aluno"])
    assert [r["final"] for r in evolucao["redacoes"]] == [600]


def test_email_vale_por_versao(cenario, mailoutbox, django_capture_on_commit_callbacks):
    original = cenario["redacao"]
    with django_capture_on_commit_callbacks(execute=True):
        _corrigir(cenario, original)
    nova = servicos.reescrever(cenario["aluno"], original, texto=NOVA)
    with django_capture_on_commit_callbacks(execute=True):
        _corrigir(cenario, nova)
    assert len(mailoutbox) == 2


def test_reescrita_em_pdf_e_exclusao_da_conta(cenario, django_capture_on_commit_callbacks):
    original = cenario["redacao"]
    _corrigir(cenario, original)
    nova = servicos.reescrever(
        cenario["aluno"],
        original,
        arquivo=SimpleUploadedFile("r.pdf", pdfs.simples(), content_type="application/pdf"),
    )
    assert (nova.versao, nova.formato) == (2, "pdf")
    dados, _arquivos = servicos.dados_do_usuario(cenario["aluno"].pk)
    assert sorted(item["versao"] for item in dados.values()) == [1, 2]
    with django_capture_on_commit_callbacks(execute=True):
        servicos.apagar_redacoes_do_aluno(cenario["aluno"].pk)
    assert not Redacao.objects.exists()


@pytest.mark.parametrize(
    ("antes", "depois", "esperado"),
    [
        ("um dois", "um dois", [("igual", "um dois")]),
        (
            "um dois três",
            "um três",
            [("igual", "um "), ("removido", "dois "), ("igual", "três")],
        ),
    ],
)
def test_diferencas(antes, depois, esperado):
    assert comparacao.diferencas(antes, depois) == esperado


def test_tela_de_reescrita_mostra_a_correcao_anterior_ao_lado(cenario, entrar):
    original = cenario["redacao"]
    encerrar_prazo(cenario["atividade"])
    original.refresh_from_db()
    correcao.marcar_trecho(
        cenario["professor"],
        original,
        tipo=tipo("gramatica"),
        inicio=9,
        fim=15,
        comentario="Concordância.",
    )
    _corrigir(cenario, original)

    pagina = entrar(cenario["aluno"]).get(_url("reescrever", original)).content.decode()

    assert "Versão 1: 600 de 1000" in pagina
    assert "Comentário da versão 1" in pagina
    assert "Concordância." in pagina
    assert "pararam" in pagina


def test_resumo_da_correcao_so_para_o_autor_e_so_concluida(cenario):
    """RN14: nem rascunho de correção, nem a redação de outra pessoa."""
    original = cenario["redacao"]
    encerrar_prazo(cenario["atividade"])
    original.refresh_from_db()
    correcao.salvar_notas(
        cenario["professor"], original, notas=dict.fromkeys(correcao.COMPETENCIAS, 120)
    )
    aluno = cenario["aluno"]
    assert correcao.resumo_para_reescrita(aluno, original) == {"correcao": None}

    correcao.concluir(cenario["professor"], original)
    original.refresh_from_db()
    assert correcao.resumo_para_reescrita(aluno, original)["correcao"] is not None
    for outro in (criar_aluno(cenario["turma"]), cenario["professor"]):
        assert correcao.resumo_para_reescrita(outro, original) == {"correcao": None}
