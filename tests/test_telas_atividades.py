"""Telas de atividades: fluxos completos pelo navegador simulado."""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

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


# --------------------------------------------------------------- formulário
def _campos_de_data(nome, valor):
    local = timezone.localtime(valor)
    return {f"{nome}_0": local.strftime("%Y-%m-%d"), f"{nome}_1": local.strftime("%H:%M")}


def _blocos(*blocos, iniciais=0):
    """Os campos do conjunto de textos, na ordem dada."""
    dados = {
        "textos-TOTAL_FORMS": len(blocos),
        "textos-INITIAL_FORMS": iniciais,
        "textos-MIN_NUM_FORMS": 0,
        "textos-MAX_NUM_FORMS": 10,
    }
    for i, bloco in enumerate(blocos):
        for nome, valor in {"ORDER": i + 1, **bloco}.items():
            dados[f"textos-{i}-{nome}"] = valor
    return dados


def _de(texto, **campos):
    return {"origem": texto.pk, "titulo": texto.titulo, "texto": texto.texto, **campos}


def _formulario(turmas, blocos, *, iniciais=0, **campos):
    agora = timezone.now()
    return {
        "categoria": "infraestrutura",
        "tema": "Mobilidade urbana",
        "abre": "agendar",
        **_campos_de_data("inicio_em", agora + timedelta(hours=1)),
        **_campos_de_data("prazo_em", agora + timedelta(days=7)),
        "turmas": [turma.pk for turma in turmas],
        **_blocos(*blocos, iniciais=iniciais),
        **campos,
    }


ESCREVER = "atividades:atividade_escrever"


# ------------------------------------------------------------------- passos
def test_escolhe_a_tematica_e_ve_os_temas_dela(entrar):
    professor, outro = criar_professor(), criar_professor()
    meu = criar_atividade(professor, tema="Meu tema de obras", categoria="infraestrutura")
    alheio = criar_atividade(outro, tema="Tema alheio", categoria="infraestrutura")
    agora = timezone.now()
    criar_atividade(
        outro,
        tema="Ainda não abriu",
        categoria="infraestrutura",
        inicio_em=agora + timedelta(days=1),
        prazo_em=agora + timedelta(days=2),
    )
    cliente = entrar(professor)
    pagina = cliente.get(reverse("atividades:atividade_criar")).content.decode()
    assert "Qual é a temática?" in pagina
    assert "2 temas" in pagina
    assert "Sem temática" not in pagina

    url = reverse("atividades:tema_lista", args=["infraestrutura"])
    pagina = cliente.get(url).content.decode()
    assert pagina.index("Seus temas") < pagina.index(meu.tema)
    assert pagina.index("Temas de outros professores") < pagina.index(alheio.tema)
    assert "Ainda não abriu" not in pagina
    assert outro.nome not in pagina
    assert f"de={alheio.pk}" in pagina

    pagina = cliente.get(url, {"q": "obras"}).content.decode()
    assert meu.tema in pagina
    assert alheio.tema not in pagina
    pagina = cliente.get(url, {"q": "nada disso"}).content.decode()
    assert "Nenhum tema com essa busca" in pagina


def test_tema_antigo_sem_tematica_continua_reaproveitavel(entrar):
    professor = criar_professor()
    antiga = criar_atividade(professor, categoria="")
    cliente = entrar(professor)
    assert "Sem temática" in cliente.get(reverse("atividades:atividade_criar")).content.decode()
    url = reverse("atividades:tema_lista", args=["sem-categoria"])
    assert antiga.tema in cliente.get(url).content.decode()


def test_copiar_um_tema_preenche_o_formulario(entrar):
    professor = criar_professor()
    criar_turma(professor)
    original = criar_atividade(criar_professor(), tema="Para copiar", categoria="saude")
    texto = original.textos.get()
    cliente = entrar(professor)
    pagina = cliente.get(reverse(ESCREVER), {"de": original.pk}).content.decode()
    assert "Para copiar" in pagina
    assert texto.titulo in pagina
    assert 'value="saude" selected' in pagina
    assert "É uma cópia" in pagina
    for de in ("999999", "abc", "²", "9" * 40):
        assert cliente.get(reverse(ESCREVER), {"de": de}).status_code == 404


def test_professor_cria_atividade_pela_tela_na_ordem_escolhida(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    criar_aluno(turma)
    cliente = entrar(professor)
    pagina = cliente.get(reverse(ESCREVER), {"categoria": "cultura"}).content.decode()
    assert 'type="date"' in pagina
    assert turma.nome in pagina
    assert "1 aluno" in pagina
    assert 'value="cultura" selected' in pagina

    blocos = [
        {"titulo": "Segundo", "texto": "b", "ORDER": 2},
        {"titulo": "Primeiro", "texto": "Linha 1\n<script>alert(1)</script>", "ORDER": 1},
        {"titulo": "Tirado", "texto": "c", "DELETE": "on"},
    ]
    resposta = cliente.post(reverse(ESCREVER), _formulario([turma], blocos, abre="agora"))
    atividade = Atividade.objects.get()
    assert resposta["Location"] == reverse("atividades:atividade_detalhe", args=[atividade.pk])
    assert [texto.titulo for texto in atividade.textos_em_ordem()] == ["Primeiro", "Segundo"]
    detalhe = cliente.get(resposta["Location"]).content.decode()
    assert "<script>alert(1)" not in detalhe
    assert "Aberta" in detalhe
    lista = cliente.get(reverse("atividades:atividade_lista")).content.decode()
    assert atividade.tema in lista


def test_imagem_enviada_pela_tela_e_servida(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    cliente = entrar(professor)
    bloco = {
        "titulo": "Charge",
        "imagem": SimpleUploadedFile("charge.png", PNG, content_type="image/png"),
        "imagem_descricao": "Charge sobre o trânsito",
    }
    assert cliente.post(reverse(ESCREVER), _formulario([turma], [bloco])).status_code == 302
    texto = TextoMotivador.objects.get()
    imagem = cliente.get(reverse("atividades:texto_imagem", args=[texto.pk]))
    assert imagem.status_code == 200
    assert b"".join(imagem.streaming_content).startswith(b"\x89PNG")
    assert imagem["Content-Type"] == "image/png"
    assert imagem["X-Content-Type-Options"] == "nosniff"
    assert imagem["Cache-Control"] == "private, no-store"
    assert imagem["Content-Disposition"] == 'inline; filename="imagem.png"'
    sem_imagem = criar_texto(professor)
    url = reverse("atividades:texto_imagem", args=[sem_imagem.pk])
    assert cliente.get(url).status_code == 403


@pytest.mark.parametrize(
    ("blocos", "campos", "mensagem"),
    [
        ([{"titulo": "", "texto": "x"}], {}, "Dê um título"),
        ([{"titulo": "T", "texto": ""}], {}, "Escreva um texto"),
        ([], {}, "ao menos um texto"),
        ([{"titulo": "T", "texto": "x"}], {"categoria": ""}, "obrigatório"),
        (
            [{"titulo": "T", "texto": "x"}],
            {"inicio_em_0": "", "inicio_em_1": ""},
            "em que a atividade abre",
        ),
        ([{"titulo": "T", "texto": "x"}], {"turmas": []}, "ao menos uma turma"),
    ],
)
def test_formulario_volta_com_erro(entrar, blocos, campos, mensagem):
    professor = criar_professor()
    turma = criar_turma(professor)
    cliente = entrar(professor)
    resposta = cliente.post(reverse(ESCREVER), {**_formulario([turma], blocos), **campos})
    assert resposta.status_code == 200
    assert mensagem in resposta.content.decode()
    assert not Atividade.objects.exists()


def test_tela_sem_turma_aponta_para_criar_turma(entrar):
    pagina = entrar(criar_professor()).get(reverse(ESCREVER)).content.decode()
    assert "Crie uma turma" in pagina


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
    pagina = cliente.get(url).content.decode()
    assert texto.titulo in pagina
    assert "data-passos" not in pagina
    dados = _formulario([nova], [_de(texto)], iniciais=1, tema="Outro tema")
    assert cliente.post(url, dados).status_code == 302
    atividade.refresh_from_db()
    assert atividade.tema == "Outro tema"
    assert list(atividade.turmas.all()) == [nova]
    assert list(atividade.textos.all()) == [texto]


def test_editar_atividade_iniciada_nao_muda_o_tema(entrar):
    professor = criar_professor()
    texto, novo = criar_texto(professor), criar_texto(professor)
    atividade = criar_atividade(professor, textos=[texto])
    cliente = entrar(professor)
    url = reverse("atividades:atividade_editar", args=[atividade.pk])
    assert "A atividade já começou" in cliente.get(url).content.decode()

    novo_prazo = timezone.localtime(atividade.prazo_em + timedelta(days=3)).replace(
        second=0, microsecond=0
    )
    dados = {
        "categoria": "saude",
        "tema": "ignorado: o campo está desabilitado",
        **_campos_de_data("prazo_em", novo_prazo),
        **_blocos(_de(texto, ORDER=2), _de(novo, ORDER=1), iniciais=2),
    }
    assert cliente.post(url, dados).status_code == 302
    atividade.refresh_from_db()
    assert atividade.tema != "ignorado: o campo está desabilitado"
    assert atividade.categoria == "saude"
    assert atividade.prazo_em == novo_prazo
    assert list(atividade.textos_em_ordem()) == [novo, texto]
    assert EventoAuditoria.objects.filter(
        tipo="atividade_prazo_alterado", alvo_id=atividade.pk
    ).exists()

    dados = {
        "categoria": "saude",
        **_campos_de_data("prazo_em", timezone.now() - timedelta(days=1)),
        **_blocos(_de(texto), iniciais=1),
    }
    assert "depois de agora" in cliente.post(url, dados).content.decode()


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


def test_origem_forjada_nao_derruba_a_tela(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    cliente = entrar(professor)
    for valor in ("²", "-1", "9" * 40):
        bloco = {"origem": valor, "titulo": "T", "texto": "x"}
        resposta = cliente.post(reverse(ESCREVER), _formulario([turma], [bloco], iniciais=1))
        assert resposta.status_code == 200
    assert not Atividade.objects.exists()
