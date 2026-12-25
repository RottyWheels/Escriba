"""Telas do módulo redacoes: envio do aluno, listas e acesso do professor."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from escriba.nucleo.models import EventoAuditoria, TipoEvento
from escriba.redacoes import servicos
from escriba.redacoes.models import Formato, Redacao, Status
from escriba.redacoes.views import RedacaoListaView

from . import pdfs
from .fabricas import (
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_redacao,
    criar_turma,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def pasta_de_arquivos(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def cenario():
    turma = criar_turma()
    atividade = criar_atividade(turma.professor, turmas=[turma], tema="Mobilidade urbana")
    return {"turma": turma, "atividade": atividade, "aluno": criar_aluno(turma)}


def _url_enviar(atividade):
    return reverse("redacoes:enviar", args=[atividade.pk])


# ------------------------------------------------------- atividades do aluno
def test_lista_do_aluno_mostra_enviar_editar_e_primeiro_envio(entrar, cenario):
    """RF17."""
    turma, aluno = cenario["turma"], cenario["aluno"]
    sem_envio = criar_atividade(turma.professor, turmas=[turma], tema="Sem envio")
    redacao = servicos.enviar(aluno, cenario["atividade"], texto="Minha redação")
    agora = timezone.now()
    criar_atividade(
        turma.professor,
        turmas=[turma],
        tema="Perdi o prazo",
        inicio_em=agora - timedelta(days=3),
        prazo_em=agora - timedelta(days=1),
    )
    pagina = entrar(aluno).get(reverse("redacoes:minhas_atividades")).content.decode()
    assert f'href="{_url_enviar(sem_envio)}">Escrever</a>' in pagina
    assert f'href="{_url_enviar(cenario["atividade"])}">Editar envio</a>' in pagina
    primeiro = timezone.localtime(redacao.primeiro_envio_em).strftime("%d/%m/%Y %H:%M")
    assert f"Primeiro envio em {primeiro}" in pagina
    assert "Perdi o prazo" in pagina
    assert "Não enviada" in pagina
    assert pagina.count("Escrever</a>") == 1


def test_redacao_em_correcao_nao_tem_editar(entrar, cenario):
    criar_redacao(cenario["aluno"], cenario["atividade"], status=Status.EM_CORRECAO)
    pagina = entrar(cenario["aluno"]).get(reverse("redacoes:minhas_atividades")).content.decode()
    assert "Editar envio" not in pagina
    assert "Em correção" in pagina


def test_aluno_pendente_ve_so_o_aviso(entrar, cenario):
    cliente = entrar(criar_aluno(cenario["turma"], aprovado=False))
    pagina = cliente.get(reverse("redacoes:minhas_atividades")).content.decode()
    assert "depois que o professor aprovar" in pagina
    assert "Mobilidade urbana" not in pagina


# --------------------------------------------------------------------- envio
def test_aluno_envia_em_texto_e_ve_a_redacao(entrar, cenario):
    """RF15."""
    cliente = entrar(cenario["aluno"])
    resposta = cliente.post(
        _url_enviar(cenario["atividade"]), {"formato": "texto", "texto": "Minha redação."}
    )
    redacao = Redacao.objects.get()
    assert resposta.status_code == 302
    assert resposta["Location"] == reverse("redacoes:detalhe", args=[redacao.pk])
    pagina = cliente.get(resposta["Location"]).content.decode()
    assert "Minha redação." in pagina
    assert "Editar envio" in pagina


def test_edicao_comeca_com_o_ultimo_texto(entrar, cenario):
    """RF16."""
    servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Último texto enviado")
    pagina = entrar(cenario["aluno"]).get(_url_enviar(cenario["atividade"])).content.decode()
    assert "Último texto enviado</textarea>" in pagina
    assert "O novo envio substitui o anterior" in pagina


def test_aluno_envia_em_pdf(entrar, cenario):
    """RF31."""
    cliente = entrar(cenario["aluno"])
    resposta = cliente.post(
        _url_enviar(cenario["atividade"]),
        {"formato": "pdf", "texto": "ignorado", "arquivo": pdfs.arquivo(pdfs.simples(2))},
    )
    assert resposta.status_code == 302
    redacao = Redacao.objects.get()
    assert (redacao.formato, redacao.texto, redacao.pdf_paginas) == (Formato.PDF, None, 2)
    pagina = cliente.get(resposta["Location"]).content.decode()
    assert "com 2 páginas" in pagina
    assert reverse("redacoes:pdf", args=[redacao.pk]) in pagina


@pytest.mark.parametrize(
    ("dados", "mensagem"),
    [
        ({"formato": "pdf"}, "Escolha o arquivo PDF."),
        ({"formato": "texto", "texto": "   "}, "Escreva a redação antes de enviar."),
        ({"formato": "pdf", "arquivo": pdfs.arquivo(b"MZ")}, "não é um PDF válido"),
        ({"formato": "docx"}, "Faça uma escolha válida"),
    ],
    ids=["sem-arquivo", "sem-texto", "nao-e-pdf", "formato-invalido"],
)
def test_envio_invalido_mostra_o_erro(entrar, cenario, dados, mensagem):
    resposta = entrar(cenario["aluno"]).post(_url_enviar(cenario["atividade"]), dados)
    assert resposta.status_code == 200
    assert mensagem in resposta.content.decode()
    assert not Redacao.objects.exists()


def test_envio_depois_do_prazo_da_403(entrar, cenario):
    """RS01: a tela também confere o prazo; o POST não chega ao serviço."""
    agora = timezone.now()
    encerrada = criar_atividade(
        cenario["turma"].professor,
        turmas=[cenario["turma"]],
        inicio_em=agora - timedelta(days=2),
        prazo_em=agora - timedelta(seconds=1),
    )
    cliente = entrar(cenario["aluno"])
    assert cliente.get(_url_enviar(encerrada)).status_code == 403
    resposta = cliente.post(_url_enviar(encerrada), {"formato": "texto", "texto": "Atrasada"})
    assert resposta.status_code == 403
    assert not Redacao.objects.exists()


def test_reenvio_com_correcao_comecada_da_403(entrar, cenario):
    """RS02."""
    criar_redacao(cenario["aluno"], cenario["atividade"], status=Status.EM_CORRECAO)
    cliente = entrar(cenario["aluno"])
    resposta = cliente.post(_url_enviar(cenario["atividade"]), {"formato": "texto", "texto": "x"})
    assert resposta.status_code == 403


def test_prazo_que_acaba_durante_o_envio_mostra_o_erro(entrar, cenario, monkeypatch):
    """A tela abriu no prazo, mas o serviço confere de novo na hora de gravar."""

    def prazo_acabou(*_args, **_kwargs):
        raise servicos.ErroDeRegra(
            "O prazo desta atividade terminou. O envio não foi aceito.", codigo="prazo_encerrado"
        )

    monkeypatch.setattr(servicos, "enviar", prazo_acabou)
    resposta = entrar(cenario["aluno"]).post(
        _url_enviar(cenario["atividade"]), {"formato": "texto", "texto": "No limite"}
    )
    assert resposta.status_code == 200
    assert "O prazo desta atividade terminou" in resposta.content.decode()


# --------------------------------------------------------- redações do aluno
def test_aluno_lista_as_proprias_redacoes_com_status(entrar, cenario):
    """RF18."""
    criar_redacao(cenario["aluno"], cenario["atividade"], status=Status.CONCLUIDA)
    colega = criar_redacao(atividade=cenario["atividade"])
    pagina = entrar(cenario["aluno"]).get(reverse("redacoes:minhas_redacoes")).content.decode()
    assert "Mobilidade urbana" in pagina
    assert "Corrigida" in pagina
    assert reverse("redacoes:detalhe", args=[colega.pk]) not in pagina


def test_redacao_e_exibida_escapada(entrar, cenario):
    criar_redacao(cenario["aluno"], cenario["atividade"], texto="<script>alert(1)</script>")
    redacao = Redacao.objects.get()
    pagina = entrar(cenario["aluno"]).get(reverse("redacoes:detalhe", args=[redacao.pk]))
    assert "<script>alert(1)</script>" not in pagina.content.decode()
    assert "&lt;script&gt;" in pagina.content.decode()


# ----------------------------------------------------------------- professor
def test_professor_lista_as_redacoes_das_turmas_e_filtra_por_atividade(entrar, cenario):
    """RF19: autor, horário e se já foi corrigida."""
    turma, professor = cenario["turma"], cenario["turma"].professor
    outra = criar_atividade(professor, turmas=[turma], tema="Outra atividade")
    criar_redacao(cenario["aluno"], cenario["atividade"], status=Status.CONCLUIDA)
    segunda = criar_redacao(atividade=outra)
    de_outro_professor = criar_redacao()
    cliente = entrar(professor)
    lista = reverse("redacoes:lista")
    pagina = cliente.get(lista).content.decode()
    assert cenario["aluno"].nome in pagina
    assert segunda.aluno.nome in pagina
    assert "Corrigida" in pagina
    assert "Aguardando correção" in pagina
    assert de_outro_professor.aluno.nome not in pagina
    filtrada = cliente.get(lista, {"atividade": outra.pk}).content.decode()
    assert segunda.aluno.nome in filtrada
    assert cenario["aluno"].nome not in filtrada
    # Atividade de outro professor ou valor estranho: o filtro é ignorado.
    for valor in (de_outro_professor.atividade_id, "abc"):
        assert cenario["aluno"].nome in cliente.get(lista, {"atividade": valor}).content.decode()


def test_lista_nao_registra_acesso_e_o_detalhe_registra(entrar, cenario):
    """ADR 0020: abrir a redação de um aluno fica na trilha; a lista mostra só nomes."""
    redacao = criar_redacao(cenario["aluno"], cenario["atividade"], texto="Conteúdo do aluno")
    professor = cenario["turma"].professor
    cliente = entrar(professor)
    cliente.get(reverse("redacoes:lista"))
    assert not EventoAuditoria.objects.filter(tipo=TipoEvento.REDACAO_ACESSADA).exists()
    pagina = cliente.get(reverse("redacoes:detalhe", args=[redacao.pk])).content.decode()
    assert "Conteúdo do aluno" in pagina
    assert cenario["aluno"].nome in pagina
    assert "Editar envio" not in pagina
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.REDACAO_ACESSADA)
    assert (evento.ator_id, evento.alvo_id) == (professor.pk, redacao.pk)


def test_aluno_abrir_a_propria_redacao_nao_e_auditado(entrar, cenario):
    redacao = criar_redacao(cenario["aluno"], cenario["atividade"])
    entrar(cenario["aluno"]).get(reverse("redacoes:detalhe", args=[redacao.pk]))
    assert not EventoAuditoria.objects.filter(tipo=TipoEvento.REDACAO_ACESSADA).exists()


# ----------------------------------------------------------------------- PDF
def test_pdf_e_servido_com_cabecalhos_seguros_e_auditado(entrar, cenario):
    """ADR 0017: nome genérico, sem cache, nosniff e sandbox; todo download na trilha."""
    redacao = servicos.enviar(
        cenario["aluno"],
        cenario["atividade"],
        arquivo=pdfs.arquivo(pdfs.simples(), "Nome Do Aluno.pdf"),
    )
    professor = cenario["turma"].professor
    resposta = entrar(professor).get(reverse("redacoes:pdf", args=[redacao.pk]))
    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "application/pdf"
    assert resposta["X-Content-Type-Options"] == "nosniff"
    assert resposta["Cache-Control"] == "private, no-store"
    assert resposta["Content-Security-Policy"] == "sandbox"
    assert resposta["Content-Disposition"] == 'attachment; filename="redacao.pdf"'
    conteudo = b"".join(resposta.streaming_content)
    assert conteudo.startswith(b"%PDF-")
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.REDACAO_PDF_ACESSADO)
    assert (evento.ator_id, evento.alvo_id) == (professor.pk, redacao.pk)


def test_redacao_em_texto_nao_tem_pdf(entrar, cenario):
    redacao = criar_redacao(cenario["aluno"], cenario["atividade"])
    resposta = entrar(cenario["aluno"]).get(reverse("redacoes:pdf", args=[redacao.pk]))
    assert resposta.status_code == 404


# ------------------------------------------------------------------- menus
def test_menus_levam_as_redacoes(entrar):
    pagina_aluno = entrar(criar_aluno()).get(reverse("contas:painel")).content.decode()
    assert f'href="{reverse("redacoes:minhas_redacoes")}"' in pagina_aluno
    assert f'href="{reverse("redacoes:minhas_atividades")}"' in pagina_aluno
    pagina_professor = entrar(criar_professor()).get(reverse("contas:painel")).content.decode()
    assert f'href="{reverse("redacoes:lista")}"' in pagina_professor


def test_professor_filtra_as_redacoes_por_turma_e_situacao(entrar, cenario):
    """ADR 0055: os filtros se somam; turma de outro professor é ignorada."""
    turma, professor = cenario["turma"], cenario["turma"].professor
    antiga = criar_turma(professor, arquivada=True, nome="Turma antiga")
    corrigida = criar_redacao(cenario["aluno"], cenario["atividade"], status=Status.CONCLUIDA)
    pendente = criar_redacao(criar_aluno(turma), cenario["atividade"])
    da_antiga = criar_redacao(criar_aluno(antiga))
    de_fora = criar_redacao()
    cliente = entrar(professor)

    def listadas(**filtros):
        resposta = cliente.get(reverse("redacoes:lista"), filtros)
        return set(resposta.context["redacoes"])

    todas = {corrigida, pendente, da_antiga}
    assert listadas() == todas
    assert listadas(turma=turma.pk) == {corrigida, pendente}
    assert listadas(turma=antiga.pk) == {da_antiga}
    assert listadas(situacao=Status.AGUARDANDO) == {pendente, da_antiga}
    assert listadas(turma=turma.pk, situacao=Status.CONCLUIDA) == {corrigida}
    for filtros in ({"turma": de_fora.turma_id}, {"turma": "abc"}, {"situacao": "apagada"}):
        assert listadas(**filtros) == todas
    assert listadas(turma=antiga.pk, situacao=Status.CONCLUIDA) == set()
    vazia = cliente.get(
        reverse("redacoes:lista"), {"turma": antiga.pk, "situacao": Status.CONCLUIDA}
    ).content.decode()
    assert "Nenhuma redação com estes filtros." in vazia
    assert "Limpar filtros" in vazia
    assert "Turma antiga (arquivada)" in vazia
    assert de_fora.turma.nome not in vazia


def test_lista_de_redacoes_em_paginas_mantem_os_filtros(entrar, cenario, monkeypatch):
    """ADR 0055."""
    monkeypatch.setattr(RedacaoListaView, "paginate_by", 2)
    turma = cenario["turma"]
    for nome in ("Ana", "Bia", "Caio"):
        criar_redacao(criar_aluno(turma, nome=nome), cenario["atividade"])
    cliente = entrar(turma.professor)
    lista = reverse("redacoes:lista")
    primeira = cliente.get(lista, {"turma": turma.pk})
    assert [r.aluno.nome for r in primeira.context["redacoes"]] == ["Ana", "Bia"]
    assert f'href="?turma={turma.pk}&page=2"' in primeira.content.decode()
    assert "3 redações" in primeira.content.decode()
    segunda = cliente.get(lista, {"turma": turma.pk, "page": 2})
    assert [r.aluno.nome for r in segunda.context["redacoes"]] == ["Caio"]


@pytest.mark.parametrize(
    ("dias", "esperado"),
    [(0, "O prazo termina hoje."), (1, "Falta 1 dia."), (7, "Faltam 7 dias.")],
)
def test_tela_de_escrita_diz_quantos_dias_faltam(entrar, cenario, monkeypatch, dias, esperado):
    agora = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(timezone, "now", lambda: agora)
    atividade = criar_atividade(
        cenario["turma"].professor,
        turmas=[cenario["turma"]],
        inicio_em=agora - timedelta(days=1),
        prazo_em=agora + timedelta(days=dias, hours=1),
    )
    pagina = entrar(cenario["aluno"]).get(_url_enviar(atividade)).content.decode()
    assert esperado in pagina


def test_tela_de_escrita_traz_os_textos_motivadores(entrar, cenario):
    texto = cenario["atividade"].textos_em_ordem().first()
    pagina = entrar(cenario["aluno"]).get(_url_enviar(cenario["atividade"])).content.decode()
    assert f"Texto 1: {texto.titulo}" in pagina
    assert texto.texto in pagina
