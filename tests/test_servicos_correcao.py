"""Serviços do módulo correcao: marcadores, notas, conclusão, auditoria e PDF marcado."""

import io
import re

import pikepdf
import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.urls import reverse

from escriba.contas.servicos import excluir_conta
from escriba.correcao import marcacao, servicos
from escriba.correcao.models import Correcao, Marcador
from escriba.correcao.servicos import ErroDeRegra
from escriba.nucleo.models import EventoAuditoria, TipoEvento
from escriba.redacoes import _desenhador
from escriba.redacoes import servicos as redacoes
from escriba.redacoes.models import Redacao, Status

from . import pdfs
from .fabricas import criar_aluno, criar_professor, tipo
from .fabricas import criar_redacao_vencida as criar_redacao
from .regras import erro_de_regra

pytestmark = pytest.mark.django_db
TEXTO = "O carro andou. Depois o carro parou, e o Carro voltou; o carrossel girou."
NOTAS = {f"nota_c{i}": 160 for i in range(1, 6)}


@pytest.fixture(autouse=True)
def pasta_de_arquivos(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def redacao():
    return criar_redacao(texto=TEXTO)


@pytest.fixture
def professor(redacao):
    return redacao.turma.professor


def _redacao_em_pdf(paginas: int = 2) -> Redacao:
    nome = default_storage.save("redacoes/teste.pdf", ContentFile(pdfs.simples(paginas)))
    return criar_redacao(formato="pdf", pdf_nome=nome, pdf_tamanho=1, pdf_paginas=paginas)


def _posicao(trecho: str, ocorrencia: int = 0) -> tuple[int, int]:
    inicio = -1
    for _ in range(ocorrencia + 1):
        inicio = TEXTO.index(trecho, inicio + 1)
    return inicio, inicio + len(trecho)


# ------------------------------------------------------------- marcadores
def test_marcar_trecho_inicia_a_correcao(redacao, professor):
    """A primeira marcação tira a redação de "aguardando" e congela o texto (RS02)."""
    inicio, fim = _posicao("andou")
    [marcador] = servicos.marcar_trecho(
        professor, redacao, tipo=tipo(), inicio=inicio, fim=fim, comentario=" Verbo "
    )
    assert (marcador.inicio, marcador.fim, marcador.comentario) == (inicio, fim, "Verbo")
    redacao.refresh_from_db()
    assert redacao.status == Status.EM_CORRECAO
    assert Correcao.objects.get().professor == professor
    with pytest.raises(ErroDeRegra):  # depois do prazo; o congelamento está em test_prazo_correcao
        redacoes.enviar(redacao.aluno, redacao.atividade, texto="Troca")


def test_repeticao_marca_todas_as_ocorrencias_da_palavra(redacao, professor):
    """RF23: palavra inteira, sem diferenciar maiúsculas; "carrossel" fica de fora."""
    inicio, fim = _posicao("carro", 1)
    marcadores = servicos.marcar_trecho(
        professor, redacao, tipo=tipo("repeticao"), inicio=inicio, fim=fim
    )
    assert [TEXTO[m.inicio : m.fim] for m in marcadores] == ["carro", "carro", "Carro"]
    assert len({m.grupo for m in marcadores}) == 1
    assert marcadores[0].grupo is not None


def test_repeticao_de_pedaco_de_palavra_marca_so_o_trecho(redacao, professor):
    inicio, fim = _posicao("arro")
    marcadores = servicos.marcar_trecho(
        professor, redacao, tipo=tipo("repeticao"), inicio=inicio, fim=fim
    )
    assert [(m.inicio, m.fim) for m in marcadores] == [(inicio, fim)]


@pytest.mark.parametrize(
    ("inicio", "fim", "mensagem"),
    [
        (5, 5, "Selecione"),
        (-1, 3, "Selecione"),
        (0, len(TEXTO) + 1, "Selecione"),
        (14, 15, "palavra"),
    ],
    ids=["vazio", "negativo", "depois-do-fim", "so-espaco"],
)
def test_trecho_invalido(redacao, professor, inicio, fim, mensagem):
    with pytest.raises(ErroDeRegra, match=mensagem):
        servicos.marcar_trecho(professor, redacao, tipo=tipo(), inicio=inicio, fim=fim)
    assert not Marcador.objects.exists()
    redacao.refresh_from_db()
    assert redacao.status == Status.AGUARDANDO


def test_comentario_longo_demais(redacao, professor):
    with pytest.raises(ErroDeRegra, match="1000"):
        servicos.marcar_trecho(
            professor, redacao, tipo=tipo(), inicio=0, fim=1, comentario="a" * 1001
        )


def test_marcar_area_no_pdf():
    """RF32."""
    redacao = _redacao_em_pdf()
    marcador = servicos.marcar_area(
        redacao.turma.professor,
        redacao,
        tipo=tipo("gramatica"),
        pagina=2,
        x=0.1,
        y=0.2,
        largura=0.5,
        altura=0.1,
    )
    assert (marcador.pagina, marcador.inicio) == (2, None)


@pytest.mark.parametrize(
    ("mudanca", "mensagem"),
    [
        ({"pagina": 3}, "página não existe"),
        ({"pagina": 0}, "página não existe"),
        ({"x": 0.9}, "dentro da página"),
        ({"altura": 0}, "dentro da página"),
        ({"y": -0.1}, "dentro da página"),
    ],
)
def test_area_invalida(mudanca, mensagem):
    redacao = _redacao_em_pdf()
    area = {"pagina": 1, "x": 0.1, "y": 0.1, "largura": 0.2, "altura": 0.2, **mudanca}
    with pytest.raises(ErroDeRegra, match=mensagem):
        servicos.marcar_area(redacao.turma.professor, redacao, tipo=tipo(), **area)


def test_formato_errado(redacao, professor):
    with erro_de_regra("formato_errado"):
        servicos.marcar_area(
            professor, redacao, tipo=tipo(), pagina=1, x=0, y=0, largura=0.1, altura=0.1
        )
    em_pdf = _redacao_em_pdf()
    with erro_de_regra("formato_errado"):
        servicos.marcar_trecho(em_pdf.turma.professor, em_pdf, tipo=tipo(), inicio=0, fim=1)


def test_excluir_marcador_da_repeticao_apaga_o_grupo(redacao, professor):
    inicio, fim = _posicao("carro")
    grupo = servicos.marcar_trecho(
        professor, redacao, tipo=tipo("repeticao"), inicio=inicio, fim=fim
    )
    [sozinho] = servicos.marcar_trecho(professor, redacao, tipo=tipo(), inicio=0, fim=1)
    assert servicos.excluir_marcador(professor, grupo[1]) == 3
    assert list(Marcador.objects.all()) == [sozinho]
    assert servicos.excluir_marcador(professor, sozinho) == 1


# ------------------------------------------------------------- permissões
@pytest.mark.parametrize("quem", ["aluno", "outro_professor", "professor_pendente"])
def test_so_o_professor_da_turma_grava(redacao, quem):
    """RS04: aluno nunca grava nota, comentário nem marcador."""
    usuario = {
        "aluno": redacao.aluno,
        "outro_professor": criar_professor(),
        "professor_pendente": criar_professor(aprovado=False),
    }[quem]
    with erro_de_regra("sem_permissao"):
        servicos.marcar_trecho(usuario, redacao, tipo=tipo(), inicio=0, fim=1)
    with erro_de_regra("sem_permissao"):
        servicos.salvar_notas(usuario, redacao, notas=NOTAS)
    assert not Correcao.objects.exists()


def test_professor_atual_da_turma_assume_a_correcao(redacao, professor):
    """Regra decidida 4 do ADR 0018: o acesso segue o professor atual da turma."""
    servicos.marcar_trecho(professor, redacao, tipo=tipo(), inicio=0, fim=1)
    novo = criar_professor()
    redacao.turma.professor = novo
    redacao.turma.save()
    servicos.marcar_trecho(novo, redacao, tipo=tipo(), inicio=2, fim=7)
    with pytest.raises(ErroDeRegra):
        servicos.marcar_trecho(professor, redacao, tipo=tipo(), inicio=2, fim=7)


# ------------------------------------------------------------------ notas
def test_salvar_notas_calcula_a_nota_final(redacao, professor):
    """RF25 e RF27."""
    correcao = servicos.salvar_notas(professor, redacao, notas=NOTAS, comentario="Bom texto.")
    assert correcao.nota_final == 800
    assert correcao.comentario == "Bom texto."
    parcial = servicos.salvar_notas(professor, redacao, notas={"nota_c1": 200})
    assert parcial.nota_final is None


@pytest.mark.parametrize("valor", [100, 240, -40])
def test_nota_fora_da_escala_e_recusada(redacao, professor, valor):
    with erro_de_regra("nota_invalida"):
        servicos.salvar_notas(professor, redacao, notas={"nota_c2": valor})


def test_mudanca_de_nota_e_auditada_sem_valores(redacao, professor):
    """ADR 0007 e 0018: a trilha guarda só ids."""
    servicos.salvar_notas(professor, redacao, notas=NOTAS)
    servicos.salvar_notas(professor, redacao, notas=NOTAS, comentario="Só o comentário mudou")
    servicos.salvar_notas(professor, redacao, notas={**NOTAS, "nota_c1": 200})
    eventos = EventoAuditoria.objects.filter(tipo=TipoEvento.NOTA_ALTERADA)
    assert eventos.count() == 2
    evento = eventos.first()
    assert evento.ator_id == professor.pk
    assert evento.alvo_tipo == "correcao.correcao"
    assert evento.dados == {}


def test_comentario_geral_longo_demais(redacao, professor):
    with pytest.raises(ErroDeRegra, match="5000"):
        servicos.salvar_notas(professor, redacao, notas={}, comentario="a" * 5001)


# ---------------------------------------------------------- concluir e reabrir
def test_concluir_exige_as_cinco_notas(redacao, professor):
    servicos.salvar_notas(professor, redacao, notas={"nota_c1": 200})
    with erro_de_regra("notas_incompletas"):
        servicos.concluir(professor, redacao)


def test_concluir_mostra_ao_aluno_e_trava_a_edicao(redacao, professor):
    """RN14, RF26 e RF29."""
    servicos.salvar_notas(professor, redacao, notas=NOTAS)
    correcao = servicos.concluir(professor, redacao)
    redacao.refresh_from_db()
    assert redacao.status == Status.CONCLUIDA
    assert correcao.concluida_em is not None
    assert list(Correcao.objects.visiveis_para(redacao.aluno)) == [correcao]
    with erro_de_regra("correcao_concluida"):
        servicos.marcar_trecho(professor, redacao, tipo=tipo(), inicio=0, fim=1)
    with erro_de_regra("correcao_concluida"):
        servicos.salvar_notas(professor, redacao, notas=NOTAS)


def test_reabrir_volta_ao_rascunho(redacao, professor):
    """RF26: voltar e ajustar; o aluno deixa de ver até concluir de novo."""
    servicos.salvar_notas(professor, redacao, notas=NOTAS)
    servicos.concluir(professor, redacao)
    correcao = servicos.reabrir(professor, redacao)
    redacao.refresh_from_db()
    assert redacao.status == Status.EM_CORRECAO
    assert correcao.concluida_em is None
    assert not Correcao.objects.visiveis_para(redacao.aluno).exists()
    servicos.salvar_notas(professor, redacao, notas={**NOTAS, "nota_c5": 200})
    servicos.concluir(professor, redacao)


def test_concluir_envia_um_email_ao_aluno_sem_dados_da_correcao(
    redacao, professor, settings, mailoutbox, django_capture_on_commit_callbacks
):
    """ADR 0052: só o aviso e o link, que pede login."""
    servicos.salvar_notas(professor, redacao, notas=NOTAS, comentario="Segredo do comentário")
    with django_capture_on_commit_callbacks(execute=True):
        servicos.concluir(professor, redacao)
    [email] = mailoutbox
    assert email.to == [redacao.aluno.email]
    [(html, _tipo)] = email.alternatives
    link = reverse("correcao:resultado", args=[redacao.pk])
    privados = [
        "Segredo",
        "800",
        professor.nome,
        redacao.turma.nome,
        redacao.atividade.tema,
        "O carro andou",
    ]
    for corpo in (email.body, html):
        assert link in corpo
        sem_link = corpo.replace(f"{settings.SITE_URL}{link}", "")
        if corpo == html:
            sem_link = re.sub(r"<[^>]+>", " ", sem_link)  # estilos inline têm números
        for privado in privados:
            assert privado not in sem_link
    assert Correcao.objects.get().email_enviado_em is not None


def test_reabrir_e_concluir_de_novo_nao_repete_o_email(
    redacao, professor, mailoutbox, django_capture_on_commit_callbacks
):
    servicos.salvar_notas(professor, redacao, notas=NOTAS)
    with django_capture_on_commit_callbacks(execute=True):
        servicos.concluir(professor, redacao)
        servicos.reabrir(professor, redacao)
    with django_capture_on_commit_callbacks(execute=True):
        servicos.concluir(professor, redacao)
    assert len(mailoutbox) == 1


def test_falha_no_email_nao_desfaz_a_conclusao_e_tenta_de_novo(
    redacao, professor, mailoutbox, django_capture_on_commit_callbacks, monkeypatch, caplog
):
    def falhar(*args, **kwargs):
        raise OSError("sem servidor")

    servicos.salvar_notas(professor, redacao, notas=NOTAS)
    with monkeypatch.context() as remendo:
        remendo.setattr(servicos, "enviar_email", falhar)
        with django_capture_on_commit_callbacks(execute=True):
            servicos.concluir(professor, redacao)
    redacao.refresh_from_db()
    assert redacao.status == Status.CONCLUIDA
    assert Correcao.objects.get().email_enviado_em is None
    assert redacao.aluno.email not in caplog.text
    servicos.reabrir(professor, redacao)
    with django_capture_on_commit_callbacks(execute=True):
        servicos.concluir(professor, redacao)
    assert len(mailoutbox) == 1


def test_reabrir_o_que_nao_foi_concluido_e_recusado(redacao, professor):
    servicos.salvar_notas(professor, redacao, notas=NOTAS)
    with erro_de_regra("status_inesperado"):
        servicos.reabrir(professor, redacao)
    with erro_de_regra("sem_permissao"):
        servicos.reabrir(redacao.aluno, redacao)


# ------------------------------------------------------------- PDF marcado
def test_pdf_marcado_desenha_as_areas_sem_rasterizar():
    """RF33."""
    redacao = _redacao_em_pdf()
    professor = redacao.turma.professor
    servicos.marcar_area(
        professor, redacao, tipo=tipo(), pagina=2, x=0.1, y=0.1, largura=0.2, altura=0.1
    )
    correcao = Correcao.objects.get()
    resultado = servicos.pdf_marcado(redacao, correcao)
    with pikepdf.open(io.BytesIO(resultado)) as pdf:
        assert len(pdf.pages) == 2
        segunda = b"".join(c.read_bytes() for c in pdf.pages[1].obj.Contents)
        primeira = pdf.pages[0].Contents.read_bytes()
    assert b"(1 ORT) Tj" in segunda
    assert b"(Minha redacao) Tj" in segunda  # texto original continua lá
    assert b"ORT" not in primeira


def test_pdf_marcado_com_falha_no_processo(monkeypatch):
    from escriba.redacoes import pdf

    class Resultado:
        returncode = 2
        stdout = b""
        stderr = b""

    monkeypatch.setattr(pdf.subprocess, "run", lambda *a, **k: Resultado())
    with erro_de_regra("pdf_marcado_falhou"):
        pdf.desenhar(pdfs.simples(), [])


@pytest.mark.parametrize(
    ("rotacao", "esperado"),
    [
        (0, (10.0, 70.0, 30.0, 90.0)),
        (90, (10.0, 10.0, 30.0, 50.0)),
        (180, (70.0, 10.0, 90.0, 30.0)),
        (270, (70.0, 50.0, 90.0, 90.0)),
    ],
)
def test_desenhador_converte_a_area_exibida_para_o_pdf(rotacao, esperado):
    """Página 100x100: área exibida de (0.1, 0.1) a (0.3, 0.3)."""
    resultado = _desenhador.para_pdf([0, 0, 100, 100], rotacao, 0.1, 0.1, 0.2, 0.2)
    if rotacao in (90, 270):
        # Na página deitada, largura e altura exibidas trocam de eixo.
        resultado = _desenhador.para_pdf([0, 0, 100, 100], rotacao, 0.1, 0.1, 0.4, 0.2)
    assert tuple(round(v, 6) for v in resultado) == esperado


def test_desenhador_por_dentro():
    areas = [
        {
            "pagina": 1,
            "x": 0,
            "y": 0,
            "largura": 0.5,
            "altura": 0.5,
            "cor": "#a8381c",
            "rotulo": "1 (x)\\",
        }
    ]
    resultado = _desenhador.desenhar(pdfs.simples(), areas)
    with pikepdf.open(io.BytesIO(resultado)) as pdf:
        conteudo = b"".join(c.read_bytes() for c in pdf.pages[0].obj.Contents)
    assert b"(1 x) Tj" in conteudo
    assert b"0.659 0.220 0.110 RG" in conteudo


# --------------------------------------------------------------- marcação
def test_pedacos_com_marcadores_sobrepostos():
    class M:
        def __init__(self, pk, inicio, fim):
            self.pk, self.inicio, self.fim = pk, inicio, fim

    fora, dentro = M(1, 0, 10), M(2, 2, 5)
    resultado = marcacao.pedacos("0123456789ab", [dentro, fora])
    assert [p.texto for p in resultado] == ["01", "234", "56789", "ab"]
    assert [p.principal for p in resultado] == [fora, dentro, fora, None]
    assert [p.fecham for p in resultado] == [[], [dentro], [fora], []]


def test_ocorrencias_ignora_trecho_vazio():
    assert marcacao.ocorrencias("abc", "  ") == []


# ------------------------------------------------------------------- LGPD
def test_excluir_aluno_apaga_correcao_e_marcadores(
    redacao, professor, django_capture_on_commit_callbacks
):
    servicos.marcar_trecho(professor, redacao, tipo=tipo(), inicio=0, fim=1)
    servicos.salvar_notas(professor, redacao, notas=NOTAS)
    with django_capture_on_commit_callbacks(execute=True):
        excluir_conta(redacao.aluno)
    assert not Correcao.objects.exists()
    assert not Marcador.objects.exists()


def test_excluir_professor_mantem_a_correcao(redacao, professor):
    servicos.salvar_notas(professor, redacao, notas=NOTAS)
    excluir_conta(professor)
    assert Correcao.objects.get().professor.nome == "Conta excluída"


def test_aluno_sem_turma_nao_corrige():
    aluno = criar_aluno()
    redacao = criar_redacao()
    with pytest.raises(ErroDeRegra):
        servicos.concluir(aluno, redacao)


def test_area_que_passa_da_borda_por_arredondamento_e_encolhida():
    """O navegador manda porcentagens com duas casas: 7% + 93% não pode ser recusado
    pelo CHECK do banco por causa do ponto flutuante."""
    redacao = _redacao_em_pdf()
    marcador = servicos.marcar_area(
        redacao.turma.professor,
        redacao,
        tipo=tipo(),
        pagina=1,
        x=0.07,
        y=0.07,
        largura=0.93,
        altura=0.9300001,
    )
    assert marcador.x <= 1 - marcador.largura
    assert marcador.y <= 1 - marcador.altura
