"""Serviços e políticas do módulo atividades (RF07 a RF09, ADR 0018 e 0071)."""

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


def _de(gravado: TextoMotivador, **campos) -> servicos.DadosDeTexto:
    """O bloco como a tela o devolve, sem mudança."""
    return servicos.DadosDeTexto(
        **{
            "origem": gravado.pk,
            "titulo": gravado.titulo,
            "texto": gravado.texto,
            "imagem_descricao": gravado.imagem_descricao or "",
            **campos,
        }
    )


def _gravar_texto(professor, **campos) -> TextoMotivador:
    """Um texto escrito numa atividade nova."""
    campos.setdefault("titulo", "T")
    bloco = servicos.DadosDeTexto(**campos)
    atividade = servicos.criar_atividade(professor, **_dados(professor, textos=[bloco]))
    return atividade.textos_em_ordem().get()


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
    texto = _gravar_texto(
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
    texto = _gravar_texto(professor, titulo="T", imagem=_imagem(conteudo), imagem_descricao="d")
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
    texto = _gravar_texto(professor, titulo="T", imagem=_imagem(girada), imagem_descricao="d")
    with servicos.abrir_imagem(texto) as arquivo, Image.open(arquivo) as imagem:
        assert imagem.size == (2, 4)
        assert not imagem.getexif()


def test_recusa_imagem_que_nao_abre(midia):
    professor = criar_professor()
    with erro_de_regra("imagem_ilegivel"):
        _gravar_texto(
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
        _gravar_texto(professor, titulo="T", imagem=_imagem(b"<svg></svg>"), imagem_descricao="x")
    monkeypatch.setattr(servicos, "TAMANHO_MAXIMO_IMAGEM", 10)
    with erro_de_regra("imagem_grande"):
        _gravar_texto(professor, titulo="T", imagem=_imagem(), imagem_descricao="x")
    assert _arquivos(midia) == []
    assert not TextoMotivador.objects.exists()


def test_texto_precisa_de_conteudo_titulo_e_descricao_da_imagem():
    professor = criar_professor()
    with erro_de_regra("texto_vazio"):
        _gravar_texto(professor, titulo="T", texto="   ")
    with erro_de_regra("texto_sem_titulo"):
        _gravar_texto(professor, titulo=" ", texto="x")
    with erro_de_regra("imagem_sem_descricao"):
        _gravar_texto(professor, titulo="T", imagem=_imagem())
    with pytest.raises(ErroDeRegra, match="caracteres"):
        _gravar_texto(professor, titulo="T", texto="a" * (servicos.TAMANHO_MAXIMO_TEXTO + 1))


def test_falha_no_banco_apaga_a_imagem_nova(midia, monkeypatch):
    def falhar(**campos):
        raise RuntimeError("banco fora")

    monkeypatch.setattr(TextoMotivador.objects, "create", falhar)
    with pytest.raises(RuntimeError):
        _gravar_texto(criar_professor(), titulo="T", imagem=_imagem(), imagem_descricao="x")
    assert _arquivos(midia) == []


# ------------------------------------------------- textos de uma atividade
def _agendada(professor, *textos):
    agora = timezone.now()
    return criar_atividade(
        professor,
        textos=list(textos),
        inicio_em=agora + timedelta(days=1),
        prazo_em=agora + timedelta(days=2),
    )


def _editar(professor, atividade, textos, **campos):
    return servicos.editar_atividade(
        professor,
        atividade,
        **{
            "categoria": atividade.categoria,
            "tema": atividade.tema,
            "inicio_em": atividade.inicio_em,
            "prazo_em": atividade.prazo_em,
            "turmas": list(atividade.turmas.all()),
            "textos": textos,
            **campos,
        },
    )


def test_texto_sem_mudanca_continua_o_mesmo_registro():
    professor = criar_professor()
    texto = criar_texto(professor)
    atividade = _agendada(professor, texto)
    _editar(professor, atividade, [_de(texto)])
    assert list(atividade.textos_em_ordem()) == [texto]
    assert TextoMotivador.objects.count() == 1


def test_mudar_um_texto_cria_outro_e_nao_altera_quem_usa_o_antigo():
    professor = criar_professor()
    texto = criar_texto(professor, titulo="Original")
    primeira, segunda = criar_atividade(professor, textos=[texto]), _agendada(professor, texto)
    _editar(professor, segunda, [_de(texto, titulo="Mudado")])
    assert primeira.textos_em_ordem().get().titulo == "Original"
    assert segunda.textos_em_ordem().get().titulo == "Mudado"


def test_texto_que_ninguem_usa_e_apagado_com_a_imagem(midia, django_capture_on_commit_callbacks):
    professor = criar_professor()
    texto = _gravar_texto(professor, imagem=_imagem(), imagem_descricao="d")
    atividade = texto.atividades.get()
    with django_capture_on_commit_callbacks(execute=True):
        _editar(professor, atividade, [_de(texto, imagem=_imagem(WEBP))])
    novo = atividade.textos_em_ordem().get()
    assert not TextoMotivador.objects.filter(pk=texto.pk).exists()
    assert _arquivos(midia) == [novo.imagem_nome.split("/")[-1]]
    with django_capture_on_commit_callbacks(execute=True):
        _editar(professor, atividade, [_de(novo, texto="Só texto", remover_imagem=True)])
    assert atividade.textos_em_ordem().get().imagem_nome is None
    assert _arquivos(midia) == []


def test_remover_a_imagem_de_texto_so_de_imagem_e_recusado(midia):
    professor = criar_professor()
    texto = _gravar_texto(professor, imagem=_imagem(), imagem_descricao="d")
    with erro_de_regra("texto_vazio"):
        _editar(professor, texto.atividades.get(), [_de(texto, remover_imagem=True)])
    assert TextoMotivador.objects.get().imagem_nome == texto.imagem_nome


def test_copia_o_tema_aberto_de_outro_professor(midia):
    autor, outro = criar_professor(), criar_professor()
    original = _gravar_texto(autor, texto="t", imagem=_imagem(), imagem_descricao="d")
    Atividade.objects.filter(textos=original).update(inicio_em=timezone.now() - timedelta(hours=1))
    atividade = servicos.criar_atividade(outro, **_dados(outro, textos=[_de(original)]))
    copia = atividade.textos_em_ordem().get()
    assert copia.pk != original.pk
    assert copia.autor == outro
    assert copia.imagem_nome != original.imagem_nome
    with servicos.abrir_imagem(copia) as arquivo, servicos.abrir_imagem(original) as de_origem:
        assert arquivo.read() == de_origem.read()


def test_tema_de_outro_professor_antes_de_abrir_fica_fora_do_alcance():
    autor, outro = criar_professor(), criar_professor()
    texto = criar_texto(autor)
    agendada = _agendada(autor, texto)
    assert servicos.tema_para_copiar(outro, agendada.pk) is None
    assert servicos.temas_do_professor(outro) == []
    assert texto not in TextoMotivador.objects.visiveis_para(outro)
    with erro_de_regra("texto_motivador_invalido"):
        servicos.criar_atividade(outro, **_dados(outro, textos=[_de(texto)]))
    assert servicos.tema_para_copiar(autor, agendada.pk).proprio


def test_temas_iguais_aparecem_uma_vez_e_os_seus_primeiro():
    professor, outro = criar_professor(), criar_professor()
    texto = criar_texto(professor)
    criar_atividade(professor, textos=[texto], tema="Repetido")
    criar_atividade(professor, textos=[texto], tema="Repetido")
    criar_atividade(outro, tema="De outro")
    temas = servicos.temas_do_professor(professor)
    assert [(tema.atividade.tema, tema.proprio) for tema in temas] == [
        ("Repetido", True),
        ("De outro", False),
    ]
    assert servicos.temas_do_professor(criar_professor(aprovado=False)) == []


def test_falha_ao_copiar_apaga_a_copia_da_imagem(midia, monkeypatch):
    professor = criar_professor()
    original = _gravar_texto(professor, imagem=_imagem(), imagem_descricao="d")

    def falhar(**campos):
        raise RuntimeError("banco fora")

    monkeypatch.setattr(TextoMotivador.objects, "create", falhar)
    with pytest.raises(RuntimeError):
        _editar(professor, original.atividades.get(), [_de(original, titulo="Outro")])
    assert _arquivos(midia) == [original.imagem_nome.split("/")[-1]]


def test_imagem_sumida_do_disco_vira_erro_de_regra(midia):
    professor = criar_professor()
    original = _gravar_texto(professor, imagem=_imagem(), imagem_descricao="d")
    default_storage.delete(original.imagem_nome)
    with erro_de_regra("imagem_ilegivel"):
        _editar(professor, original.atividades.get(), [_de(original, titulo="Outro")])


def test_limite_de_textos_por_atividade():
    professor = criar_professor()
    bloco = servicos.DadosDeTexto(titulo="T", texto="x")
    textos = [bloco] * (servicos.MAXIMO_DE_TEXTOS_POR_ATIVIDADE + 1)
    with erro_de_regra("textos_demais"):
        servicos.criar_atividade(professor, **_dados(professor, textos=textos))
    assert not Atividade.objects.exists()


# ---------------------------------------------------------------- atividades
def _dados(professor, **campos):
    agora = timezone.now()
    campos.setdefault("categoria", "infraestrutura")
    campos.setdefault("tema", "Desafios da mobilidade urbana")
    campos.setdefault("inicio_em", agora + timedelta(hours=1))
    campos.setdefault("prazo_em", agora + timedelta(days=7))
    campos.setdefault("turmas", [criar_turma(professor)])
    if "textos" not in campos:
        campos["textos"] = [_de(criar_texto(professor))]
    return campos


def test_cria_atividade_com_turmas_e_textos_em_ordem():
    professor = criar_professor()
    textos = [criar_texto(professor), criar_texto(professor)]
    blocos = [_de(texto) for texto in textos[::-1]]
    atividade = servicos.criar_atividade(professor, **_dados(professor, textos=blocos))
    assert list(atividade.textos_em_ordem()) == textos[::-1]
    assert atividade.turmas.count() == 1
    assert atividade.categoria == "infraestrutura"
    assert atividade.situacao() == "agendada"


def test_sem_inicio_a_atividade_abre_agora():
    professor = criar_professor()
    atividade = servicos.criar_atividade(professor, **_dados(professor, inicio_em=None))
    assert atividade.situacao() == "aberta"


def test_temática_obrigatoria_na_nova_e_opcional_na_antiga():
    professor = criar_professor()
    for categoria in ("", "inventada"):
        with erro_de_regra("sem_categoria"):
            servicos.criar_atividade(professor, **_dados(professor, categoria=categoria))
    antiga = criar_atividade(professor, categoria="")
    blocos = [_de(texto) for texto in antiga.textos.all()]
    _editar(professor, antiga, blocos)
    assert antiga.categoria == ""
    # A temática se escolhe mesmo depois de a atividade abrir, e não volta a ficar vazia.
    _editar(professor, antiga, blocos, categoria="saude")
    antiga.refresh_from_db()
    assert antiga.categoria == "saude"
    with erro_de_regra("sem_categoria"):
        _editar(professor, antiga, blocos, categoria="")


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


def test_turma_precisa_ser_do_professor():
    professor = criar_professor()
    with erro_de_regra("turma_invalida"):
        servicos.criar_atividade(professor, **_dados(professor, turmas=[criar_turma()]))
    arquivada = criar_turma(professor, arquivada=True)
    with erro_de_regra("turma_invalida"):
        servicos.criar_atividade(professor, **_dados(professor, turmas=[arquivada]))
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


def test_depois_do_inicio_o_tema_e_as_turmas_nao_mudam():
    professor = criar_professor()
    primeiro, segundo = criar_texto(professor), criar_texto(professor)
    atividade = criar_atividade(professor, textos=[primeiro, segundo])
    terceiro = criar_texto(professor)
    prazo = atividade.prazo_em + timedelta(days=1)
    _editar(professor, atividade, [_de(segundo), _de(terceiro), _de(primeiro)], prazo_em=prazo)
    assert list(atividade.textos_em_ordem()) == [segundo, terceiro, primeiro]
    _editar(professor, atividade, [_de(terceiro)])
    assert list(atividade.textos_em_ordem()) == [terceiro]

    with pytest.raises(ErroDeRegra, match="já começou"):
        _editar(professor, atividade, [_de(terceiro)], tema="Outro")
    with pytest.raises(ErroDeRegra, match="já começou"):
        _editar(professor, atividade, [_de(terceiro)], turmas=[criar_turma(professor)])


def test_prazo_nunca_vai_para_antes_de_agora_e_a_mudanca_e_auditada():
    """Regra decidida 3 (ADR 0018)."""
    professor = criar_professor()
    atividade = criar_atividade(professor)
    blocos = [_de(texto) for texto in atividade.textos.all()]
    with erro_de_regra("prazo_no_passado"):
        _editar(professor, atividade, blocos, prazo_em=timezone.now() - timedelta(minutes=1))
    atividade.refresh_from_db()
    novo_prazo = timezone.now() + timedelta(days=30)
    _editar(professor, atividade, blocos, prazo_em=novo_prazo)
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
    blocos = [_de(texto) for texto in atividade.textos.all()]
    _editar(professor, atividade, blocos, prazo_em=agora + timedelta(days=1))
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
            categoria="outros",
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
    texto = _gravar_texto(professor, imagem=_imagem(), imagem_descricao="d")
    atividade = texto.atividades.get()
    turma = atividade.turmas.get()
    Atividade.objects.filter(pk=atividade.pk).update(inicio_em=timezone.now() - timedelta(hours=1))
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
    texto = _gravar_texto(
        criar_professor(), titulo="T", imagem=_imagem(saida.getvalue()), imagem_descricao="d"
    )
    with servicos.abrir_imagem(texto) as arquivo:
        assert b"Rua Tal" not in arquivo.read()


def test_png_com_transparencia_continua_transparente():
    saida = io.BytesIO()
    Image.new("P", (4, 2)).save(saida, format="PNG", transparency=0)
    texto = _gravar_texto(
        criar_professor(), titulo="T", imagem=_imagem(saida.getvalue()), imagem_descricao="d"
    )
    with servicos.abrir_imagem(texto) as arquivo, Image.open(arquivo) as imagem:
        assert imagem.info["transparency"] == 0
