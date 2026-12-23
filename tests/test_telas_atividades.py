"""Telas de atividades e textos motivadores: fluxos completos pelo navegador simulado."""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from escriba.atividades.formularios import FORMATO_DATA_HORA
from escriba.atividades.models import Atividade, TextoMotivador
from escriba.nucleo.models import EventoAuditoria

from .fabricas import (
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_texto,
    criar_turma,
)
from .imagens import png

pytestmark = pytest.mark.django_db
PNG = png()


@pytest.fixture(autouse=True)
def midia(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def _data(valor):
    return timezone.localtime(valor).strftime(FORMATO_DATA_HORA)


# ------------------------------------------------------------------ textos
def test_professor_cria_texto_com_imagem_e_ve_a_imagem(entrar):
    professor = criar_professor()
    cliente = entrar(professor)
    resposta = cliente.post(
        reverse("atividades:texto_criar"),
        {
            "titulo": "Charge",
            "texto": "Linha 1\n<script>alert(1)</script>",
            "imagem": SimpleUploadedFile("charge.png", PNG, content_type="image/png"),
            "imagem_descricao": "Charge sobre o trânsito",
        },
    )
    texto = TextoMotivador.objects.get()
    assert resposta.status_code == 302
    assert resposta["Location"] == reverse("atividades:texto_detalhe", args=[texto.pk])

    pagina = cliente.get(resposta["Location"]).content.decode()
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in pagina
    assert "<script>alert(1)" not in pagina
    assert 'alt="Charge sobre o trânsito"' in pagina

    imagem = cliente.get(reverse("atividades:texto_imagem", args=[texto.pk]))
    assert imagem.status_code == 200
    assert b"".join(imagem.streaming_content).startswith(b"\x89PNG")
    assert imagem["Content-Type"] == "image/png"
    assert imagem["X-Content-Type-Options"] == "nosniff"
    assert imagem["Cache-Control"] == "private, no-store"
    assert imagem["Content-Disposition"] == 'inline; filename="imagem.png"'


def test_imagem_invalida_volta_com_erro_no_formulario(entrar):
    cliente = entrar(criar_professor())
    resposta = cliente.post(
        reverse("atividades:texto_criar"),
        {
            "titulo": "Falsa",
            "imagem": SimpleUploadedFile("x.png", b"<svg/>", content_type="image/png"),
            "imagem_descricao": "x",
        },
    )
    assert resposta.status_code == 200
    assert "PNG, JPEG ou WebP" in resposta.content.decode()
    assert not TextoMotivador.objects.exists()


def test_texto_sem_imagem_nao_tem_rota_de_imagem(entrar):
    texto = criar_texto()
    cliente = entrar(texto.autor)
    assert cliente.get(reverse("atividades:texto_imagem", args=[texto.pk])).status_code == 403
    assert texto.titulo in cliente.get(reverse("atividades:texto_lista")).content.decode()


def test_edita_e_exclui_texto_livre(entrar):
    texto = criar_texto()
    cliente = entrar(texto.autor)
    url = reverse("atividades:texto_editar", args=[texto.pk])
    assert cliente.get(url).status_code == 200
    resposta = cliente.post(url, {"titulo": "Novo título", "texto": "Novo texto"})
    assert resposta.status_code == 302
    texto.refresh_from_db()
    assert texto.titulo == "Novo título"

    resposta = cliente.post(url, {"titulo": "Novo título", "texto": ""})
    assert "Escreva um texto" in resposta.content.decode()

    resposta = cliente.post(reverse("atividades:texto_excluir", args=[texto.pk]))
    assert resposta["Location"] == reverse("atividades:texto_lista")
    assert not TextoMotivador.objects.filter(pk=texto.pk).exists()


def test_texto_em_atividade_iniciada_so_duplica(entrar):
    """Regra decidida 2 (ADR 0018): editar e excluir dão 403; duplicar cria a cópia."""
    texto = criar_texto()
    criar_atividade(texto.autor, textos=[texto])
    cliente = entrar(texto.autor)
    assert cliente.get(reverse("atividades:texto_editar", args=[texto.pk])).status_code == 403
    assert cliente.get(reverse("atividades:texto_excluir", args=[texto.pk])).status_code == 403
    detalhe = cliente.get(reverse("atividades:texto_detalhe", args=[texto.pk])).content.decode()
    assert "Duplique para fazer uma versão nova" in detalhe

    resposta = cliente.post(reverse("atividades:texto_duplicar", args=[texto.pk]))
    copia = TextoMotivador.objects.exclude(pk=texto.pk).get()
    assert resposta["Location"] == reverse("atividades:texto_detalhe", args=[copia.pk])
    assert cliente.get(reverse("atividades:texto_editar", args=[copia.pk])).status_code == 200


def test_exclusao_que_perdeu_a_vez_mostra_mensagem(entrar, monkeypatch):
    """Se uma atividade passou a usar o texto entre a página e o envio, o serviço recusa."""
    from escriba.atividades import views

    texto = criar_texto()
    cliente = entrar(texto.autor)
    monkeypatch.setattr(views.TextoExcluirView, "checar_objeto", lambda self: None)
    criar_atividade(texto.autor, textos=[texto])
    resposta = cliente.post(reverse("atividades:texto_excluir", args=[texto.pk]), follow=True)
    assert "em uso" in resposta.content.decode()
    assert TextoMotivador.objects.filter(pk=texto.pk).exists()


def test_professor_edita_texto_com_imagem_e_remove(entrar, midia):
    professor = criar_professor()
    cliente = entrar(professor)
    cliente.post(
        reverse("atividades:texto_criar"),
        {
            "titulo": "Com imagem",
            "texto": "t",
            "imagem": SimpleUploadedFile("a.png", PNG),
            "imagem_descricao": "d",
        },
    )
    texto = TextoMotivador.objects.get()
    url = reverse("atividades:texto_editar", args=[texto.pk])
    pagina = cliente.get(url).content.decode()
    assert "Remover a imagem atual" in pagina
    resposta = cliente.post(url, {"titulo": "Com imagem", "texto": "t", "remover_imagem": "on"})
    assert resposta.status_code == 302
    texto.refresh_from_db()
    assert not texto.tem_imagem


# --------------------------------------------------------------- atividades
def _formulario(turmas, posicoes, **campos):
    agora = timezone.now()
    dados = {
        "tema": "Mobilidade urbana",
        "inicio_em": _data(agora + timedelta(hours=1)),
        "prazo_em": _data(agora + timedelta(days=7)),
        "turmas": [turma.pk for turma in turmas],
        **{f"texto_{texto.pk}": posicao for texto, posicao in posicoes},
    }
    return {**dados, **campos}


def test_professor_cria_atividade_pela_tela_na_ordem_escolhida(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    primeiro, segundo, fora = (criar_texto(professor) for _ in range(3))
    cliente = entrar(professor)
    pagina = cliente.get(reverse("atividades:atividade_criar")).content.decode()
    assert 'type="datetime-local"' in pagina
    assert turma.nome in pagina

    resposta = cliente.post(
        reverse("atividades:atividade_criar"),
        _formulario([turma], [(primeiro, 2), (segundo, 1), (fora, "")]),
    )
    atividade = Atividade.objects.get()
    assert resposta["Location"] == reverse("atividades:atividade_detalhe", args=[atividade.pk])
    assert list(atividade.textos_em_ordem()) == [segundo, primeiro]
    detalhe = cliente.get(resposta["Location"]).content.decode()
    assert detalhe.index(segundo.titulo) < detalhe.index(primeiro.titulo)
    assert "Agendada" in detalhe
    lista = cliente.get(reverse("atividades:atividade_lista")).content.decode()
    assert atividade.tema in lista


def test_criar_atividade_sem_texto_volta_com_erro(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    texto = criar_texto(professor)
    cliente = entrar(professor)
    resposta = cliente.post(
        reverse("atividades:atividade_criar"), _formulario([turma], [(texto, "")])
    )
    assert resposta.status_code == 200
    assert "ao menos um texto" in resposta.content.decode()


def test_tela_vazia_aponta_para_criar_turma_e_texto(entrar):
    cliente = entrar(criar_professor())
    pagina = cliente.get(reverse("atividades:atividade_criar")).content.decode()
    assert "Crie uma turma" in pagina
    assert "Crie um texto motivador" in pagina


def test_editar_atividade_agendada_muda_turmas(entrar):
    professor = criar_professor()
    turma, nova = criar_turma(professor), criar_turma(professor)
    texto = criar_texto(professor)
    agora = timezone.now()
    atividade = criar_atividade(
        professor,
        turmas=[turma],
        textos=[texto],
        inicio_em=agora + timedelta(days=1),
        prazo_em=agora + timedelta(days=2),
    )
    cliente = entrar(professor)
    url = reverse("atividades:atividade_editar", args=[atividade.pk])
    assert cliente.get(url).status_code == 200
    resposta = cliente.post(url, _formulario([nova], [(texto, 1)], tema="Outro tema"))
    assert resposta.status_code == 302
    atividade.refresh_from_db()
    assert atividade.tema == "Outro tema"
    assert list(atividade.turmas.all()) == [nova]


def test_editar_atividade_iniciada_muda_so_prazo_e_textos(entrar):
    professor = criar_professor()
    texto, novo = criar_texto(professor), criar_texto(professor)
    atividade = criar_atividade(professor, textos=[texto])
    cliente = entrar(professor)
    url = reverse("atividades:atividade_editar", args=[atividade.pk])
    pagina = cliente.get(url).content.decode()
    assert "A atividade já começou" in pagina

    novo_prazo = timezone.localtime(atividade.prazo_em + timedelta(days=3)).replace(
        second=0, microsecond=0
    )
    resposta = cliente.post(
        url,
        {
            "tema": "ignorado: o campo está desabilitado",
            "prazo_em": _data(novo_prazo),
            f"texto_{texto.pk}": 2,
            f"texto_{novo.pk}": 1,
        },
    )
    assert resposta.status_code == 302
    atividade.refresh_from_db()
    assert atividade.tema != "ignorado: o campo está desabilitado"
    assert atividade.prazo_em == novo_prazo
    assert list(atividade.textos_em_ordem()) == [novo, texto]
    assert EventoAuditoria.objects.filter(
        tipo="atividade_prazo_alterado", alvo_id=atividade.pk
    ).exists()

    resposta = cliente.post(
        url, {"prazo_em": _data(timezone.now() - timedelta(days=1)), f"texto_{texto.pk}": 1}
    )
    assert "depois de agora" in resposta.content.decode()


def test_professor_atual_da_turma_ve_mas_nao_edita(entrar):
    """Regra decidida 4 e RN13 (ADR 0018)."""
    autor, novo = criar_professor(), criar_professor()
    turma = criar_turma(autor)
    atividade = criar_atividade(autor, turmas=[turma])
    turma.professor = novo
    turma.save()
    cliente = entrar(novo)
    detalhe = cliente.get(reverse("atividades:atividade_detalhe", args=[atividade.pk]))
    assert detalhe.status_code == 200
    assert "Editar" not in detalhe.content.decode()
    lista = cliente.get(reverse("atividades:atividade_lista")).content.decode()
    assert "de outro professor" in lista
    url = reverse("atividades:atividade_editar", args=[atividade.pk])
    assert cliente.get(url).status_code == 403


# ------------------------------------------------------------------- aluno
def test_aluno_ve_abertas_e_encerradas_da_turma(entrar):
    turma = criar_turma()
    agora = timezone.now()
    aberta = criar_atividade(turma.professor, turmas=[turma], tema="Aberta")
    encerrada = criar_atividade(
        turma.professor,
        turmas=[turma],
        tema="Encerrada",
        inicio_em=agora - timedelta(days=3),
        prazo_em=agora - timedelta(days=1),
    )
    criar_atividade(
        turma.professor,
        turmas=[turma],
        tema="Agendada",
        inicio_em=agora + timedelta(days=1),
        prazo_em=agora + timedelta(days=2),
    )
    cliente = entrar(criar_aluno(turma))
    pagina = cliente.get(reverse("redacoes:minhas_atividades")).content.decode()
    assert "Aberta" in pagina
    assert "Encerrada" in pagina
    assert "Agendada" not in pagina
    assert 'href="/minhas-atividades/"' in pagina  # atalho no menu do aluno
    for atividade in (aberta, encerrada):
        url = reverse("atividades:atividade_detalhe", args=[atividade.pk])
        assert cliente.get(url).status_code == 200


def test_aluno_pendente_ve_so_o_aviso(entrar):
    turma = criar_turma()
    criar_atividade(turma.professor, turmas=[turma], tema="Tema secreto")
    cliente = entrar(criar_aluno(turma, aprovado=False))
    pagina = cliente.get(reverse("redacoes:minhas_atividades")).content.decode()
    assert "depois que o professor aprovar" in pagina
    assert "Tema secreto" not in pagina


def test_atalho_criar_atividade_na_lista_e_no_painel(entrar):
    """RF11: o botão fica em Atividades e fora do menu (ADR 0034), e é atalho no painel
    (ADR 0059)."""
    cliente = entrar(criar_professor())
    pagina = cliente.get(reverse("atividades:atividade_lista")).content.decode()
    assert f'href="{reverse("atividades:atividade_criar")}"' in pagina
    pagina = cliente.get(reverse("contas:painel")).content.decode()
    assert f'href="{reverse("atividades:atividade_criar")}"' in pagina
    assert reverse("atividades:atividade_criar") not in pagina.split("</nav>")[0]
    pendente = entrar(criar_professor(aprovado=False))
    pagina = pendente.get(reverse("contas:painel")).content.decode()
    assert reverse("atividades:atividade_criar") not in pagina
