"""Serviços e políticas do módulo atividades (RF07 a RF09, RF34 e ADR 0018)."""

import io
from datetime import timedelta

import pytest
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from escriba.atividades import politicas, servicos
from escriba.atividades.models import Atividade, TextoMotivador
from escriba.atividades.servicos import ErroDeRegra
from escriba.nucleo.models import EventoAuditoria

from .fabricas import (
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_texto,
    criar_turma,
)
from .imagens import exif_com, jpeg, png, webp
from .regras import erro_de_regra

pytestmark = pytest.mark.django_db

PNG = png()
JPEG = jpeg()
WEBP = webp()


@pytest.fixture(autouse=True)
def midia(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def _imagem(conteudo=PNG, nome="foto.png"):
    return SimpleUploadedFile(nome, conteudo, content_type="image/png")


def _arquivos(midia):
    pasta = midia / servicos.PASTA_DAS_IMAGENS
    return sorted(p.name for p in pasta.iterdir()) if pasta.exists() else []


# ----------------------------------------------------------------- imagens
@pytest.mark.parametrize(
    ("conteudo", "tipo"),
    [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp"), (b"GIF89a", None)],
    ids=["png", "jpeg", "webp", "gif"],
)
def test_tipo_da_imagem_vem_dos_bytes(conteudo, tipo):
    assert servicos.tipo_da_imagem(conteudo) == tipo


def test_cria_texto_com_imagem_fora_da_pasta_publica(midia):
    professor = criar_professor()
    texto = servicos.criar_texto(
        professor,
        titulo=" Charge ",
        imagem=_imagem(JPEG, "charge.png"),  # extensão errada: vale o conteúdo
        imagem_descricao="Charge sobre o tema",
    )
    assert texto.titulo == "Charge"
    assert texto.imagem_tipo == "image/jpeg"
    with servicos.abrir_imagem(texto) as arquivo:
        guardada = arquivo.read()
    assert texto.imagem_tamanho == len(guardada)
    assert texto.imagem_nome.startswith("textos_motivadores/")
    assert texto.imagem_nome.endswith(".jpg")
    assert "charge" not in texto.imagem_nome
    assert guardada.startswith(b"\xff\xd8\xff")


@pytest.mark.parametrize(
    ("conteudo", "tipo", "formato"),
    [
        (jpeg(exif=exif_com()), "image/jpeg", "JPEG"),
        (webp(), "image/webp", "WEBP"),
        (png(), "image/png", "PNG"),
    ],
)
def test_imagem_guardada_nao_leva_metadados(conteudo, tipo, formato):
    professor = criar_professor()
    if tipo == "image/webp":
        conteudo = _com_exif_no_webp()
    texto = servicos.criar_texto(
        professor, titulo="T", imagem=_imagem(conteudo), imagem_descricao="d"
    )
    with servicos.abrir_imagem(texto) as arquivo:
        guardada = arquivo.read()
    assert b"Rua Tal" not in guardada
    with Image.open(io.BytesIO(guardada)) as imagem:
        assert imagem.format == formato
        assert not imagem.getexif()
        assert imagem.size == (4, 2)


def _com_exif_no_webp():
    saida = io.BytesIO()
    Image.new("RGB", (4, 2)).save(saida, format="WEBP", exif=exif_com())
    return saida.getvalue()


def test_orientacao_do_exif_vai_para_os_pixels():
    professor = criar_professor()
    girada = jpeg(tamanho=(4, 2), exif=exif_com(orientacao=6))  # 90 graus: vira 2x4
    texto = servicos.criar_texto(
        professor, titulo="T", imagem=_imagem(girada), imagem_descricao="d"
    )
    with servicos.abrir_imagem(texto) as arquivo, Image.open(arquivo) as imagem:
        assert imagem.size == (2, 4)
        assert not imagem.getexif()


def test_recusa_imagem_que_nao_abre(midia):
    professor = criar_professor()
    with erro_de_regra("imagem_ilegivel"):
        servicos.criar_texto(
            professor,
            titulo="T",
            imagem=_imagem(b"\x89PNG\r\n\x1a\n" + bytes(32)),
            imagem_descricao="d",
        )
    assert _arquivos(midia) == []
    assert not TextoMotivador.objects.exists()


def test_recusa_imagem_de_tipo_falso_ou_grande_demais(midia, monkeypatch):
    professor = criar_professor()
    with erro_de_regra("imagem_formato_invalido"):
        servicos.criar_texto(
            professor, titulo="T", imagem=_imagem(b"<svg></svg>"), imagem_descricao="x"
        )
    monkeypatch.setattr(servicos, "TAMANHO_MAXIMO_IMAGEM", 10)
    with erro_de_regra("imagem_grande"):
        servicos.criar_texto(professor, titulo="T", imagem=_imagem(), imagem_descricao="x")
    assert _arquivos(midia) == []
    assert not TextoMotivador.objects.exists()


def test_texto_precisa_de_conteudo_titulo_e_descricao_da_imagem():
    professor = criar_professor()
    with erro_de_regra("texto_vazio"):
        servicos.criar_texto(professor, titulo="T", texto="   ")
    with erro_de_regra("texto_sem_titulo"):
        servicos.criar_texto(professor, titulo=" ", texto="x")
    with erro_de_regra("imagem_sem_descricao"):
        servicos.criar_texto(professor, titulo="T", imagem=_imagem())
    with pytest.raises(ErroDeRegra, match="caracteres"):
        servicos.criar_texto(professor, titulo="T", texto="a" * (servicos.TAMANHO_MAXIMO_TEXTO + 1))


def test_so_professor_aprovado_cria_texto():
    for usuario in (criar_professor(aprovado=False), criar_aluno(criar_turma())):
        with pytest.raises(ErroDeRegra):
            servicos.criar_texto(usuario, titulo="T", texto="x")


def test_falha_no_banco_apaga_a_imagem_nova(midia, monkeypatch):
    def falhar(**campos):
        raise RuntimeError("banco fora")

    monkeypatch.setattr(TextoMotivador.objects, "create", falhar)
    with pytest.raises(RuntimeError):
        servicos.criar_texto(criar_professor(), titulo="T", imagem=_imagem(), imagem_descricao="x")
    assert _arquivos(midia) == []


# ----------------------------------------------------- editar e excluir texto
def test_edita_texto_e_troca_a_imagem_depois_do_commit(midia, django_capture_on_commit_callbacks):
    professor = criar_professor()
    texto = servicos.criar_texto(professor, titulo="T", imagem=_imagem(), imagem_descricao="d")
    antigo = texto.imagem_nome
    with django_capture_on_commit_callbacks(execute=True):
        texto = servicos.editar_texto(
            professor,
            texto,
            titulo="Novo",
            texto="Agora com texto",
            imagem=_imagem(WEBP),
            imagem_descricao="Nova descrição",
        )
    assert texto.imagem_tipo == "image/webp"
    assert not default_storage.exists(antigo)
    assert _arquivos(midia) == [texto.imagem_nome.split("/")[-1]]

    with django_capture_on_commit_callbacks(execute=True):
        texto = servicos.editar_texto(
            professor, texto, titulo="Novo", texto="Agora com texto", remover_imagem=True
        )
    assert texto.imagem_nome is None
    assert texto.imagem_descricao is None
    assert _arquivos(midia) == []


def test_remover_a_imagem_de_texto_so_de_imagem_e_recusado(midia):
    professor = criar_professor()
    texto = servicos.criar_texto(professor, titulo="T", imagem=_imagem(), imagem_descricao="d")
    with erro_de_regra("texto_vazio"):
        servicos.editar_texto(professor, texto, titulo="T", remover_imagem=True)
    texto.refresh_from_db()
    assert texto.imagem_nome is not None


def test_texto_em_atividade_iniciada_fica_so_leitura(midia):
    """Regra decidida 2 (ADR 0018)."""
    professor = criar_professor()
    texto = criar_texto(professor)
    agora = timezone.now()
    criar_atividade(
        professor,
        textos=[texto],
        inicio_em=agora + timedelta(days=1),
        prazo_em=agora + timedelta(days=2),
    )
    servicos.editar_texto(professor, texto, titulo="Ainda pode", texto="x")
    criar_atividade(professor, textos=[texto])
    with erro_de_regra("texto_em_atividade_iniciada"):
        servicos.editar_texto(
            professor, texto, titulo="Não pode", texto="x", imagem=_imagem(), imagem_descricao="d"
        )
    assert _arquivos(midia) == []  # a imagem nova não ficou órfã


def test_outro_professor_nao_edita_nem_exclui():
    texto = criar_texto()
    outro = criar_professor()
    with pytest.raises(ErroDeRegra):
        servicos.editar_texto(outro, texto, titulo="x", texto="x")
    with pytest.raises(ErroDeRegra):
        servicos.excluir_texto(outro, texto)


def test_duplica_texto_com_copia_propria_da_imagem(midia):
    professor = criar_professor()
    original = servicos.criar_texto(
        professor, titulo="Original", texto="t", imagem=_imagem(), imagem_descricao="d"
    )
    criar_atividade(professor, textos=[original])
    outro = criar_professor()
    copia = servicos.duplicar_texto(outro, original)
    assert copia.autor == outro
    assert copia.titulo == "Original (cópia)"
    assert copia.imagem_nome != original.imagem_nome
    with servicos.abrir_imagem(copia) as arquivo, servicos.abrir_imagem(original) as de_origem:
        assert arquivo.read() == de_origem.read()
    servicos.editar_texto(outro, copia, titulo="Minha", texto="t", imagem_descricao="d")
    sem_imagem = servicos.duplicar_texto(outro, criar_texto(outro))
    assert sem_imagem.imagem_nome is None
    with pytest.raises(ErroDeRegra):
        servicos.duplicar_texto(criar_professor(aprovado=False), original)


def test_falha_ao_duplicar_apaga_a_copia_da_imagem(midia, monkeypatch):
    professor = criar_professor()
    original = servicos.criar_texto(professor, titulo="T", imagem=_imagem(), imagem_descricao="d")

    def falhar(**campos):
        raise RuntimeError("banco fora")

    monkeypatch.setattr(TextoMotivador.objects, "create", falhar)
    with pytest.raises(RuntimeError):
        servicos.duplicar_texto(professor, original)
    assert _arquivos(midia) == [original.imagem_nome.split("/")[-1]]


def test_exclui_texto_sem_uso_e_apaga_a_imagem(midia, django_capture_on_commit_callbacks):
    professor = criar_professor()
    texto = servicos.criar_texto(professor, titulo="T", imagem=_imagem(), imagem_descricao="d")
    em_uso = criar_texto(professor)
    criar_atividade(professor, textos=[em_uso])
    with erro_de_regra("texto_em_uso"):
        servicos.excluir_texto(professor, em_uso)
    with django_capture_on_commit_callbacks(execute=True):
        servicos.excluir_texto(professor, texto)
    assert not TextoMotivador.objects.filter(pk=texto.pk).exists()
    assert _arquivos(midia) == []


# ---------------------------------------------------------------- atividades
def _dados(professor, **campos):
    agora = timezone.now()
    campos.setdefault("tema", "Desafios da mobilidade urbana")
    campos.setdefault("inicio_em", agora + timedelta(hours=1))
    campos.setdefault("prazo_em", agora + timedelta(days=7))
    campos.setdefault("turmas", [criar_turma(professor)])
    campos.setdefault("textos", [criar_texto(professor)])
    return campos


def test_cria_atividade_com_turmas_e_textos_em_ordem():
    professor = criar_professor()
    textos = [criar_texto(professor), criar_texto(professor)]
    atividade = servicos.criar_atividade(professor, **_dados(professor, textos=textos[::-1]))
    assert list(atividade.textos_em_ordem()) == textos[::-1]
    assert atividade.turmas.count() == 1
    assert atividade.situacao() == "agendada"


@pytest.mark.parametrize(
    ("campos", "mensagem"),
    [
        ({"tema": "  "}, "tema"),
        ({"turmas": []}, "ao menos uma turma"),
        ({"textos": []}, "ao menos um texto"),
        ({"prazo_em": timezone.now() - timedelta(minutes=1)}, "depois de agora"),
        ({"inicio_em": timezone.now() + timedelta(days=8)}, "antes do prazo"),
    ],
)
def test_criar_atividade_valida_os_dados(campos, mensagem):
    professor = criar_professor()
    with pytest.raises(ErroDeRegra, match=mensagem):
        servicos.criar_atividade(professor, **_dados(professor, **campos))


def test_turma_e_texto_precisam_ser_do_professor():
    professor = criar_professor()
    with erro_de_regra("turma_invalida"):
        servicos.criar_atividade(professor, **_dados(professor, turmas=[criar_turma()]))
    arquivada = criar_turma(professor, arquivada=True)
    with erro_de_regra("turma_invalida"):
        servicos.criar_atividade(professor, **_dados(professor, turmas=[arquivada]))
    with erro_de_regra("texto_motivador_invalido"):
        servicos.criar_atividade(professor, **_dados(professor, textos=[criar_texto()]))
    pendente = criar_professor(aprovado=False)
    with erro_de_regra("sem_permissao"):
        servicos.criar_atividade(pendente, **_dados(professor))


def test_antes_do_inicio_muda_tudo_sem_auditar_se_o_prazo_fica():
    professor = criar_professor()
    dados = _dados(professor)
    atividade = servicos.criar_atividade(professor, **dados)
    nova_turma = criar_turma(professor)
    atividade = servicos.editar_atividade(
        professor, atividade, **{**dados, "tema": "Outro tema", "turmas": [nova_turma]}
    )
    assert atividade.tema == "Outro tema"
    assert list(atividade.turmas.all()) == [nova_turma]
    assert not EventoAuditoria.objects.filter(tipo="atividade_prazo_alterado").exists()


def test_depois_do_inicio_so_prazo_e_textos_mudam():
    professor = criar_professor()
    primeiro, segundo = criar_texto(professor), criar_texto(professor)
    atividade = criar_atividade(professor, textos=[primeiro, segundo])
    dados = {
        "tema": atividade.tema,
        "inicio_em": atividade.inicio_em,
        "prazo_em": atividade.prazo_em + timedelta(days=1),
        "turmas": list(atividade.turmas.all()),
    }
    terceiro = criar_texto(professor)
    servicos.editar_atividade(professor, atividade, **dados, textos=[segundo, terceiro, primeiro])
    assert list(atividade.textos_em_ordem()) == [segundo, terceiro, primeiro]
    servicos.editar_atividade(professor, atividade, **dados, textos=[terceiro])
    assert list(atividade.textos_em_ordem()) == [terceiro]

    with pytest.raises(ErroDeRegra, match="já começou"):
        servicos.editar_atividade(
            professor, atividade, **{**dados, "tema": "Outro"}, textos=[terceiro]
        )
    with pytest.raises(ErroDeRegra, match="já começou"):
        servicos.editar_atividade(
            professor, atividade, **{**dados, "turmas": [criar_turma(professor)]}, textos=[terceiro]
        )


def test_prazo_nunca_vai_para_antes_de_agora_e_a_mudanca_e_auditada():
    """Regra decidida 3 (ADR 0018)."""
    professor = criar_professor()
    atividade = criar_atividade(professor)
    dados = {
        "tema": atividade.tema,
        "inicio_em": atividade.inicio_em,
        "turmas": list(atividade.turmas.all()),
        "textos": list(atividade.textos.all()),
    }
    with erro_de_regra("prazo_no_passado"):
        servicos.editar_atividade(
            professor, atividade, **dados, prazo_em=timezone.now() - timedelta(minutes=1)
        )
    novo_prazo = timezone.now() + timedelta(days=30)
    servicos.editar_atividade(professor, atividade, **dados, prazo_em=novo_prazo)
    atividade.refresh_from_db()
    assert atividade.prazo_em == novo_prazo
    evento = EventoAuditoria.objects.get(tipo="atividade_prazo_alterado")
    assert (evento.ator_id, evento.alvo_id) == (professor.pk, atividade.pk)
    assert evento.alvo_tipo == "atividades.atividade"
    assert evento.dados == {}


def test_atividade_encerrada_pode_ganhar_prazo_novo():
    professor = criar_professor()
    agora = timezone.now()
    atividade = criar_atividade(
        professor, inicio_em=agora - timedelta(days=2), prazo_em=agora - timedelta(days=1)
    )
    servicos.editar_atividade(
        professor,
        atividade,
        tema=atividade.tema,
        inicio_em=atividade.inicio_em,
        prazo_em=agora + timedelta(days=1),
        turmas=atividade.turmas.all(),
        textos=atividade.textos.all(),
    )
    atividade.refresh_from_db()
    assert atividade.situacao() == "aberta"


def test_so_o_autor_edita_mesmo_com_a_turma_em_outro_professor():
    """RN13 e regra decidida 4 (ADR 0018)."""
    autor, novo = criar_professor(), criar_professor()
    turma = criar_turma(autor)
    atividade = criar_atividade(autor, turmas=[turma])
    turma.professor = novo
    turma.save()
    assert atividade in Atividade.objects.visiveis_para(novo)
    assert not politicas.pode_editar_atividade(novo, atividade)
    with erro_de_regra("sem_permissao"):
        servicos.editar_atividade(
            novo,
            atividade,
            tema="x",
            inicio_em=atividade.inicio_em,
            prazo_em=atividade.prazo_em,
            turmas=[turma],
            textos=[],
        )


def test_politicas_do_aluno():
    turma = criar_turma()
    assert politicas.pode_ver_atividades_da_turma(criar_aluno(turma))
    assert not politicas.pode_ver_atividades_da_turma(criar_aluno(turma, aprovado=False))
    assert not politicas.pode_ver_atividades_da_turma(turma.professor)


# --------------------------------------------------------------- LGPD
def test_exclusao_do_aluno_nao_mexe_nas_atividades():
    """O aluno não é dono de nada em atividades: nenhum gancho de exclusão é preciso."""
    from escriba.contas.servicos import excluir_conta

    turma = criar_turma()
    atividade = criar_atividade(turma.professor, turmas=[turma])
    aluno = criar_aluno(turma)
    excluir_conta(aluno)
    assert Atividade.objects.filter(pk=atividade.pk).exists()


def test_professor_anonimizado_mantem_atividades_textos_e_imagens(midia):
    """ADR 0018: a conta do professor é anonimizada; o que ele criou fica, sem órfãos."""
    from escriba.contas.servicos import excluir_conta

    professor = criar_professor()
    texto = servicos.criar_texto(professor, titulo="T", imagem=_imagem(), imagem_descricao="d")
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma], textos=[texto])
    excluir_conta(professor)
    atividade.refresh_from_db()
    texto.refresh_from_db()
    assert atividade.autor.nome == "Conta excluída"
    assert texto.autor_id == professor.pk
    assert _arquivos(midia) == [texto.imagem_nome.split("/")[-1]]
    # O aluno da turma (arquivada) segue lendo a atividade.
    aluno = criar_aluno(turma)
    assert atividade in Atividade.objects.visiveis_para(aluno)


@pytest.mark.parametrize(
    ("formato", "opcoes"),
    [("JPEG", {"comment": b"Rua Tal, 123"}), ("WEBP", {"xmp": b"<x>Rua Tal, 123</x>"})],
)
def test_imagem_guardada_nao_leva_comentario_nem_xmp(formato, opcoes):
    saida = io.BytesIO()
    Image.new("RGB", (4, 2)).save(saida, format=formato, **opcoes)
    assert b"Rua Tal" in saida.getvalue()
    texto = servicos.criar_texto(
        criar_professor(), titulo="T", imagem=_imagem(saida.getvalue()), imagem_descricao="d"
    )
    with servicos.abrir_imagem(texto) as arquivo:
        assert b"Rua Tal" not in arquivo.read()


def test_png_com_transparencia_continua_transparente():
    saida = io.BytesIO()
    Image.new("P", (4, 2)).save(saida, format="PNG", transparency=0)
    texto = servicos.criar_texto(
        criar_professor(), titulo="T", imagem=_imagem(saida.getvalue()), imagem_descricao="d"
    )
    with servicos.abrir_imagem(texto) as arquivo, Image.open(arquivo) as imagem:
        assert imagem.info["transparency"] == 0
