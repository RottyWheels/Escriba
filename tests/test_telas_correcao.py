"""Telas do módulo correcao: corrigir (texto e PDF), notas, conclusão e resultado."""

import re

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import IntegrityError, transaction
from django.urls import reverse

from escriba.correcao import servicos
from escriba.correcao.grade import DESCRICOES, MOTIVOS
from escriba.correcao.models import NOTAS_VALIDAS, Correcao, Marcador
from escriba.nucleo.models import EventoAuditoria, TipoEvento
from escriba.redacoes.models import Status

from . import pdfs
from .fabricas import criar_redacao_vencida as criar_redacao
from .fabricas import tipo

pytestmark = pytest.mark.django_db
TEXTO = "O carro andou. Depois o carro parou."
NOTAS = {f"nota_c{i}": "160" for i in range(1, 6)}


@pytest.fixture(autouse=True)
def pasta_de_arquivos(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def redacao():
    return criar_redacao(texto=TEXTO)


@pytest.fixture
def professor(redacao, entrar):
    return entrar(redacao.turma.professor)


def _url(nome, redacao, *args):
    return reverse(f"correcao:{nome}", args=[redacao.pk, *args])


def _redacao_em_pdf():
    nome = default_storage.save("redacoes/teste.pdf", ContentFile(pdfs.simples(2)))
    return criar_redacao(formato="pdf", pdf_nome=nome, pdf_tamanho=1, pdf_paginas=2)


def _mensagens(resposta):
    return [str(m) for m in resposta.context["messages"]]


# ---------------------------------------------------------------- corrigir
def test_tela_mostra_aluno_turma_e_texto(professor, redacao):
    """RF20 e auditoria do acesso do professor (ADR 0007)."""
    resposta = professor.get(_url("corrigir", redacao))
    html = resposta.content.decode()
    assert redacao.aluno.nome in html
    assert redacao.turma.nome in html
    assert "O carro andou." in html
    assert 'data-form-marcador="texto"' in html
    assert EventoAuditoria.objects.filter(tipo=TipoEvento.REDACAO_ACESSADA).count() == 1


def test_menu_flutuante_tem_um_botao_por_tipo(professor, redacao):
    """O menu junto da seleção oferece todos os tipos; o formulário da lateral segue valendo."""
    html = professor.get(_url("corrigir", redacao)).content.decode()
    assert "data-menu-selecao" in html
    assert 'aria-label="Marcar o trecho selecionado"' in html
    for codigo in ("ortografia", "gramatica", "repeticao", "estrutura"):
        t = tipo(codigo)
        # O botão mostra só a sigla; o nome acessível traz a sigla e o nome (WCAG 2.5.3).
        assert (
            f'data-tipo="{t.pk}" aria-label="{t.sigla}: {t.nome}" title="{t.nome}">'
            f'<span class="selo-c marca--{codigo} ml-0" aria-hidden="true">'
            f"{t.sigla}</span></button>"
        ) in html
    assert 'data-form-marcador="texto"' in html


def test_legenda_dos_marcadores_na_correcao_em_texto(professor, redacao):
    html = professor.get(_url("corrigir", redacao)).content.decode()
    assert "Legenda dos marcadores" in html
    for codigo in ("ortografia", "gramatica", "repeticao", "estrutura"):
        t = tipo(codigo)
        assert f'<span class="selo-c marca--{codigo} ml-0">{t.sigla}</span> {t.nome}</li>' in html


def test_o_menu_e_o_unico_formulario_de_marcador(professor, redacao):
    html = professor.get(_url("corrigir", redacao)).content.decode()
    assert html.count("data-form-marcador") == 1
    menu = html[html.index("data-menu-selecao") : html.index("data-anuncio-menu")]
    assert f'action="{_url("marcar", redacao)}"' in menu
    assert "csrfmiddlewaretoken" in menu
    for nome in ("inicio", "fim", "trecho", "ocorrencia"):
        assert f'<input type="hidden" name="{nome}">' in menu
    assert f'<button type="submit" name="tipo" value="{tipo().pk}"' in menu
    # Os blocos que abrem e fecham são só ajuda (ADR 0054): nenhum tem formulário.
    principal = html[html.index('<main id="conteudo"') :]
    assert all("<form" not in b for b in re.findall(r"<details.*?</details>", principal, re.S))
    assert "Novo marcador" not in html
    # A redação recebe o foco para escolher o trecho pelo teclado.
    assert 'data-folha tabindex="0"' in html
    # Na coluna só a legenda se vê; a lista fica para o leitor de tela (ADR 0043).
    assert re.search(r'<div class="sr-only">\s*<section class="mt-8" id="marcadores"', html)


def test_menu_flutuante_tambem_na_correcao_em_pdf(entrar):
    redacao = _redacao_em_pdf()
    html = entrar(redacao.turma.professor).get(_url("corrigir", redacao)).content.decode()
    assert "data-menu-selecao" in html
    assert "Legenda dos marcadores" in html
    for nome in ("pagina", "x", "y", "largura", "altura"):
        assert f'<input type="hidden" name="{nome}">' in html


def test_menu_flutuante_some_com_a_correcao_concluida(professor, redacao):
    dono = redacao.turma.professor
    servicos.salvar_notas(dono, redacao, notas={f"nota_c{i}": 160 for i in range(1, 6)})
    servicos.concluir(dono, redacao)
    html = professor.get(_url("corrigir", redacao)).content.decode()
    assert "data-menu-selecao" not in html
    assert "Legenda dos marcadores" in html


def test_tela_nao_repete_ids(professor, redacao):
    """Os dois comentários (marcador e geral) não dividem o id; cada rótulo aponta para o
    seu campo (WCAG 1.3.1 e 4.1.2, achado no E2E)."""
    html = professor.get(_url("corrigir", redacao)).content.decode()
    ids = re.findall(r'\sid="([^"]+)"', html)
    assert len(ids) == len(set(ids)), sorted({i for i in ids if ids.count(i) > 1})
    assert 'for="notas_comentario">Comentário geral<' in html


def test_marcar_pela_selecao(professor, redacao):
    resposta = professor.post(
        _url("marcar", redacao),
        {"tipo": tipo().pk, "inicio": 2, "fim": 7, "comentario": "<script>x</script>"},
        follow=True,
    )
    assert _mensagens(resposta) == ["Marcador adicionado."]
    marcador = Marcador.objects.get()
    assert (marcador.inicio, marcador.fim) == (2, 7)
    html = resposta.content.decode()
    # RS05: o comentário aparece escapado; o trecho fica no <mark> com selo e nome do tipo.
    assert "&lt;script&gt;x&lt;/script&gt;" in html
    assert "<script>x</script>" not in html
    assert (
        '<mark class="marca marca--ortografia" data-comentarios="1">carro<button type="button" '
        'class="selo-c selo-c--botao marca--ortografia" popovertarget="marcador-1"' in html
    )
    assert "(marcador 1: Ortografia)" in html


def test_marcar_digitando_o_trecho_e_a_ocorrencia(professor, redacao):
    """Caminho sem JavaScript (RNF12): o trecho digitado e qual ocorrência."""
    professor.post(_url("marcar", redacao), {"tipo": tipo().pk, "trecho": "carro", "ocorrencia": 2})
    marcador = Marcador.objects.get()
    assert TEXTO[marcador.inicio : marcador.fim] == "carro"
    assert marcador.inicio == TEXTO.index("carro", 5)


def test_repeticao_pela_tela(professor, redacao):
    resposta = professor.post(
        _url("marcar", redacao),
        {"tipo": tipo("repeticao").pk, "trecho": "carro"},
        follow=True,
    )
    assert _mensagens(resposta) == ["2 ocorrências marcadas."]
    assert Marcador.objects.count() == 2


@pytest.mark.parametrize(
    ("dados", "mensagem"),
    [
        ({}, "Selecione um trecho da redação para marcar."),
        ({"trecho": "avião"}, "Esse trecho não aparece na redação."),
        ({"trecho": "carro", "ocorrencia": 3}, "Esse trecho não aparece na redação."),
        ({"inicio": 0, "fim": 999}, "Selecione um trecho do texto da redação."),
        ({"trecho": "carro", "ocorrencia": 0}, None),
    ],
)
def test_marcar_com_erro(professor, redacao, dados, mensagem):
    resposta = professor.post(_url("marcar", redacao), {"tipo": tipo().pk, **dados}, follow=True)
    # Sem âncora: a página volta no topo, onde a mensagem de erro aparece.
    assert resposta.redirect_chain[-1][0] == _url("corrigir", redacao)
    if mensagem:
        assert _mensagens(resposta) == [mensagem]
    assert not Marcador.objects.exists()


def test_tipo_invalido(professor, redacao):
    resposta = professor.post(
        _url("marcar", redacao), {"tipo": 999, "trecho": "carro"}, follow=True
    )
    assert len(_mensagens(resposta)) == 1
    assert not Marcador.objects.exists()


def test_remover_fica_no_painel_do_marcador(professor, redacao):
    """ADR 0043: o botão de remover está no painel aberto pelo selo, e não na lista."""
    servicos.marcar_trecho(
        redacao.turma.professor, redacao, tipo=tipo(), inicio=2, fim=7, comentario="Ok"
    )
    marcador = Marcador.objects.get()
    html = professor.get(_url("corrigir", redacao)).content.decode()
    painel = html[html.index('id="marcador-1" class="detalhe-marcador" popover') :]
    assert _url("excluir_marcador", redacao, marcador.pk) in painel
    assert html.count(_url("excluir_marcador", redacao, marcador.pk)) == 1
    lista = html[html.index('id="marcadores"') : html.index('class="detalhe-marcador"')]
    assert "Ok" in lista
    assert "Remover" not in lista


def test_excluir_marcador(professor, redacao):
    servicos.marcar_trecho(redacao.turma.professor, redacao, tipo=tipo(), inicio=2, fim=7)
    marcador = Marcador.objects.get()
    resposta = professor.post(_url("excluir_marcador", redacao, marcador.pk), follow=True)
    assert _mensagens(resposta) == ["Marcador removido."]
    assert not Marcador.objects.exists()


def test_excluir_grupo_da_repeticao(professor, redacao):
    servicos.marcar_trecho(
        redacao.turma.professor, redacao, tipo=tipo("repeticao"), inicio=2, fim=7
    )
    resposta = professor.post(
        _url("excluir_marcador", redacao, Marcador.objects.first().pk), follow=True
    )
    assert _mensagens(resposta) == ["2 marcadores removidos."]


def test_excluir_marcador_da_correcao_concluida_e_recusado(professor, redacao):
    dono = redacao.turma.professor
    servicos.marcar_trecho(dono, redacao, tipo=tipo(), inicio=2, fim=7)
    servicos.salvar_notas(dono, redacao, notas=dict.fromkeys(NOTAS, 160))
    servicos.concluir(dono, redacao)
    resposta = professor.post(
        _url("excluir_marcador", redacao, Marcador.objects.get().pk), follow=True
    )
    assert "Reabra" in _mensagens(resposta)[0]
    assert Marcador.objects.exists()


# ------------------------------------------------------------------- notas
def test_salvar_rascunho_e_concluir(professor, redacao):
    resposta = professor.post(
        _url("notas", redacao), {**NOTAS, "comentario": "Bom.", "acao": "salvar"}, follow=True
    )
    assert _mensagens(resposta) == ["Notas salvas."]
    assert Correcao.objects.get().nota_final == 800
    redacao.refresh_from_db()
    assert redacao.status == Status.EM_CORRECAO

    resposta = professor.post(
        _url("notas", redacao), {**NOTAS, "comentario": "Bom.", "acao": "concluir"}, follow=True
    )
    assert _mensagens(resposta) == ["Correção concluída. O aluno já pode ver o resultado."]
    redacao.refresh_from_db()
    assert redacao.status == Status.CONCLUIDA
    html = resposta.content.decode()
    assert "Reabrir para ajustar" in html
    assert "data-form-notas" not in html
    assert "800 / 1000" in html


def test_concluir_sem_as_cinco_notas(professor, redacao):
    resposta = professor.post(
        _url("notas", redacao), {"nota_c1": "200", "acao": "concluir"}, follow=True
    )
    assert _mensagens(resposta) == [
        "Para concluir, dê as cinco notas. O rodapé mostra quantas faltam."
    ]
    redacao.refresh_from_db()
    assert redacao.status == Status.EM_CORRECAO


def test_nota_fora_da_escala(professor, redacao):
    resposta = professor.post(_url("notas", redacao), {"nota_c1": "100"}, follow=True)
    assert "Faça uma escolha válida" in _mensagens(resposta)[0]
    assert not Correcao.objects.exists()


def test_reabrir(professor, redacao):
    dono = redacao.turma.professor
    servicos.salvar_notas(dono, redacao, notas=dict.fromkeys(NOTAS, 160))
    servicos.concluir(dono, redacao)
    resposta = professor.post(_url("reabrir", redacao), follow=True)
    assert "Correção reaberta" in _mensagens(resposta)[0]
    redacao.refresh_from_db()
    assert redacao.status == Status.EM_CORRECAO


@pytest.mark.parametrize("com_correcao", [False, True])
def test_reabrir_o_que_nao_esta_concluido(professor, redacao, com_correcao):
    if com_correcao:
        servicos.salvar_notas(redacao.turma.professor, redacao, notas={})
    resposta = professor.post(_url("reabrir", redacao), follow=True)
    assert _mensagens(resposta) == ["Só uma correção concluída pode ser reaberta."]


# --------------------------------------------------------------------- PDF
def test_corrigir_pdf_mostra_as_paginas_e_marca_area(entrar):
    redacao = _redacao_em_pdf()
    cliente = entrar(redacao.turma.professor)
    html = cliente.get(_url("corrigir", redacao)).content.decode()
    assert f'data-pdf="{reverse("redacoes:pdf", args=[redacao.pk])}"' in html
    assert html.count("data-pagina=") == 2
    assert "js/correcao/pdf.js" in html
    resposta = cliente.post(
        _url("marcar", redacao),
        {"tipo": tipo().pk, "pagina": 2, "x": "10", "y": "20", "largura": "30.5", "altura": "5"},
        follow=True,
    )
    assert _mensagens(resposta) == ["Marcador adicionado."]
    marcador = Marcador.objects.get()
    assert (marcador.pagina, marcador.x, marcador.largura) == (2, 0.1, 0.305)
    assert 'data-x="0.100000"' in resposta.content.decode()


def test_marcar_area_incompleta(entrar):
    redacao = _redacao_em_pdf()
    resposta = entrar(redacao.turma.professor).post(
        _url("marcar", redacao), {"tipo": tipo().pk, "pagina": 1, "x": "10"}, follow=True
    )
    assert _mensagens(resposta) == ["Marque uma área na página."]


# --------------------------------------------------------------- resultado
def _concluir(redacao):
    dono = redacao.turma.professor
    servicos.marcar_trecho(dono, redacao, tipo=tipo("gramatica"), inicio=2, fim=7, comentario="Ok")
    servicos.salvar_notas(dono, redacao, notas=dict.fromkeys(NOTAS, 160), comentario="Parabéns")
    servicos.concluir(dono, redacao)


def test_aluno_ve_o_resultado_depois_de_concluida(entrar, redacao):
    """RF28, RF29 e RN14."""
    aluno = entrar(redacao.aluno)
    url = _url("resultado", redacao)
    assert aluno.get(url).status_code == 404
    servicos.salvar_notas(redacao.turma.professor, redacao, notas=dict.fromkeys(NOTAS, 160))
    assert aluno.get(url).status_code == 404
    servicos.concluir(redacao.turma.professor, redacao)
    html = aluno.get(url).content.decode()
    assert '<span class="nota-grande">800</span>' in html
    assert "Rascunho" not in html
    detalhe = aluno.get(reverse("redacoes:detalhe", args=[redacao.pk])).content.decode()
    assert url in detalhe
    assert url in aluno.get(reverse("redacoes:minhas_redacoes")).content.decode()


def test_resultado_mostra_marcadores_e_comentarios(entrar, redacao):
    _concluir(redacao)
    html = entrar(redacao.aluno).get(_url("resultado", redacao)).content.decode()
    assert '<mark class="marca marca--gramatica" data-comentarios="1">carro' in html
    # ADR 0043: o comentário abre pelo selo, e a lista fica só para o leitor de tela.
    assert 'popovertarget="marcador-1"' in html
    assert 'id="marcador-1" class="detalhe-marcador" popover' in html
    a_vista = r'<div class="leitura__comentarios">\s*<section class="mt-8" id="marcadores"'
    assert re.search(a_vista, html)
    assert "Gramática" in html
    assert "Parabéns" in html
    assert "Remover" not in html
    # A dica com o comentário também vale para o aluno.
    assert '<p class="dica-marcador__texto">Ok</p>' in html
    assert "js/correcao/dica.js" in html


def test_dica_so_para_marcador_com_comentario(professor, redacao):
    dono = redacao.turma.professor
    servicos.marcar_trecho(dono, redacao, tipo=tipo(), inicio=2, fim=7)
    html = professor.get(_url("corrigir", redacao)).content.decode()
    assert "data-comentarios" not in html
    assert "data-dica-de" not in html

    servicos.marcar_trecho(
        dono, redacao, tipo=tipo("gramatica"), inicio=8, fim=13, comentario='<b>"verbo"</b>'
    )
    html = professor.get(_url("corrigir", redacao)).content.decode()
    assert html.count("data-comentarios") == 1
    assert 'data-comentarios="2"' in html
    assert html.count("data-dica-de") == 1
    # RS05: o comentário vem do banco e sai escapado.
    assert ('<p class="dica-marcador__texto">&lt;b&gt;&quot;verbo&quot;&lt;/b&gt;</p>') in html
    assert "<b>" not in html


def test_professor_ve_o_rascunho_como_o_aluno_vera(professor, redacao):
    servicos.salvar_notas(redacao.turma.professor, redacao, notas={"nota_c1": 200})
    html = professor.get(_url("resultado", redacao)).content.decode()
    assert "O aluno ainda não vê esta correção." in html


def test_detalhe_do_professor_leva_para_a_correcao(professor, redacao):
    html = professor.get(reverse("redacoes:detalhe", args=[redacao.pk])).content.decode()
    assert _url("corrigir", redacao) in html
    assert "Corrigir redação" in html


def test_pdf_com_as_marcacoes(entrar):
    """RF33."""
    redacao = _redacao_em_pdf()
    dono = redacao.turma.professor
    servicos.marcar_area(
        dono, redacao, tipo=tipo(), pagina=1, x=0.1, y=0.1, largura=0.2, altura=0.1
    )
    servicos.salvar_notas(dono, redacao, notas=dict.fromkeys(NOTAS, 160))
    servicos.concluir(dono, redacao)
    resposta = entrar(redacao.aluno).get(_url("resultado_pdf", redacao))
    assert resposta.status_code == 200
    assert resposta.content.startswith(b"%PDF-")
    assert resposta["Content-Disposition"] == 'attachment; filename="redacao-corrigida.pdf"'
    assert resposta["Content-Security-Policy"] == "sandbox"
    assert resposta["Cache-Control"] == "private, no-store"
    assert EventoAuditoria.objects.filter(tipo=TipoEvento.REDACAO_PDF_ACESSADO).count() == 1


def test_pdf_com_as_marcacoes_de_redacao_em_texto_nao_existe(entrar, redacao):
    _concluir(redacao)
    assert entrar(redacao.aluno).get(_url("resultado_pdf", redacao)).status_code == 404


def test_pdf_com_as_marcacoes_quando_o_desenho_falha(entrar, monkeypatch):
    redacao = _redacao_em_pdf()
    dono = redacao.turma.professor
    servicos.salvar_notas(dono, redacao, notas=dict.fromkeys(NOTAS, 160))
    servicos.concluir(dono, redacao)

    def falhar(*_args, **_kwargs):
        raise servicos.ErroDeRegra(
            "Não foi possível gerar o PDF com as marcações.", codigo="pdf_marcado_falhou"
        )

    monkeypatch.setattr(servicos, "pdf_marcado", falhar)
    resposta = entrar(redacao.aluno).get(_url("resultado_pdf", redacao), follow=True)
    assert _mensagens(resposta) == ["Não foi possível gerar o PDF com as marcações."]


def test_notas_sao_botoes_de_opcao_com_o_nivel():
    from escriba.correcao.formularios import FormularioDeNotas

    grupos = FormularioDeNotas(initial={"nota_c1": 160, "nota_c2": 0}).campos_de_nota()
    assert [o["valor"] for o in grupos[0]["opcoes"]] == ["0", "40", "80", "120", "160", "200"]
    assert [str(o["nivel"]) for o in grupos[0]["opcoes"] if o["marcada"]] == ["Bom"]
    # Zero é uma nota; competência ainda não avaliada não tem botão marcado (ADR 0065).
    assert [o["valor"] for o in grupos[1]["opcoes"] if o["marcada"]] == ["0"]
    assert not [o for o in grupos[2]["opcoes"] if o["marcada"]]


# ------------------------------------------- níveis e motivos de nota zero (ADR 0054)
def test_tela_mostra_os_niveis_e_os_motivos_de_zero(professor, redacao):
    html = professor.get(_url("corrigir", redacao)).content.decode()
    # Uma dica por nota, ligada ao botão para o leitor de tela (ADR 0065).
    assert html.count('role="tooltip" data-dica-nota') == 30
    assert 'aria-describedby="nivel-nota_c1-200"' in html
    assert 'id="nivel-nota_c1-200"' in html
    assert "Sem nota" not in html
    assert "Articula as partes do texto de forma precária." in html
    assert "Quando a redação recebe zero" in html
    for motivo in MOTIVOS.values():
        assert str(motivo.texto) in html


def test_cada_competencia_descreve_os_seis_niveis():
    assert len(DESCRICOES) == 5
    for descricoes in DESCRICOES:
        assert sorted(descricoes) == NOTAS_VALIDAS


def test_motivo_de_nota_zero_zera_as_cinco_e_o_aluno_ve(professor, redacao, entrar):
    professor.post(
        _url("notas", redacao),
        {**NOTAS, "motivo_zero": "fuga_ao_tema", "acao": "concluir"},
    )
    correcao = Correcao.objects.get(redacao=redacao)
    assert correcao.notas() == [0] * 5
    assert correcao.motivo_zero == "fuga_ao_tema"
    redacao.refresh_from_db()
    assert redacao.status == Status.CONCLUIDA

    html = entrar(redacao.aluno).get(_url("resultado", redacao)).content.decode()
    assert "Nota zero: Fuga ao tema." in " ".join(html.split())
    assert "Fuga total ao tema." in html
    # O motivo explica o zero; a descrição de cada nível não se repete.
    assert "Não articula as informações." not in html
    dados = servicos.correcoes_do_aluno(redacao.aluno_id)[redacao.pk]
    assert dados["motivo_nota_zero"] == "Fuga ao tema"


def test_resultado_descreve_o_nivel_de_cada_competencia(professor, redacao, entrar):
    professor.post(_url("notas", redacao), {**NOTAS, "nota_c4": "40", "acao": "concluir"})
    html = entrar(redacao.aluno).get(_url("resultado", redacao)).content.decode()
    assert "Articula as partes do texto de forma precária." in html
    assert "Nota zero:" not in html


def test_retirar_o_motivo_de_nota_zero(professor, redacao):
    professor.post(_url("notas", redacao), {"motivo_zero": "em_branco"})
    professor.post(_url("notas", redacao), {**NOTAS, "motivo_zero": ""})
    correcao = Correcao.objects.get(redacao=redacao)
    assert (correcao.motivo_zero, correcao.nota_final) == ("", 800)


def test_motivo_de_nota_zero_desconhecido(professor, redacao):
    professor.post(_url("notas", redacao), {"motivo_zero": "outro"})
    assert not Correcao.objects.exists()
    with pytest.raises(servicos.ErroDeRegra):
        servicos.salvar_notas(redacao.turma.professor, redacao, notas={}, motivo_zero="outro")


def test_banco_recusa_motivo_de_zero_com_pontos(redacao):
    servicos.salvar_notas(redacao.turma.professor, redacao, notas=dict.fromkeys(NOTAS, 160))
    with pytest.raises(IntegrityError), transaction.atomic():
        Correcao.objects.update(motivo_zero="ilegivel")
