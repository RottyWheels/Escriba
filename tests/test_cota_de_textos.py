"""Cota do banco de textos de cada professor (ADR 0068)."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from escriba.atividades import servicos
from escriba.atividades.models import TextoMotivador

from .fabricas import criar_professor, criar_texto
from .imagens import png

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def _imagem():
    return SimpleUploadedFile("i.png", png(), content_type="image/png")


def _arquivos(tmp_path):
    return [p for p in tmp_path.rglob("*") if p.is_file()]


def _com_imagem(professor, **campos):
    return servicos.criar_texto(
        professor, titulo="T", imagem=_imagem(), imagem_descricao="Descrição", **campos
    )


def test_limite_de_textos(monkeypatch, client, entrar):
    monkeypatch.setattr(servicos, "MAXIMO_DE_TEXTOS", 2)
    professor = criar_professor()
    original = criar_texto(professor)
    criar_texto(professor)
    with pytest.raises(servicos.ErroDeRegra) as erro:
        servicos.criar_texto(professor, titulo="T", texto="x")
    assert erro.value.codigo == "cota_de_textos"
    entrar(professor)
    resposta = client.post(reverse("atividades:texto_duplicar", args=[original.pk]), follow=True)
    assert "limite de 2 textos" in resposta.content.decode()
    assert TextoMotivador.objects.count() == 2
    # O limite é de cada professor.
    servicos.criar_texto(criar_professor(), titulo="T", texto="x")


def test_limite_de_imagens(monkeypatch, tmp_path):
    professor = criar_professor()
    primeiro = _com_imagem(professor)
    monkeypatch.setattr(servicos, "COTA_DE_IMAGENS", primeiro.imagem_tamanho * 2)
    segundo = _com_imagem(professor)
    for tentativa in (
        lambda: _com_imagem(professor),
        lambda: servicos.duplicar_texto(professor, primeiro),
    ):
        with pytest.raises(servicos.ErroDeRegra) as erro:
            tentativa()
        assert erro.value.codigo == "cota_de_imagens"
    assert len(_arquivos(tmp_path)) == 2
    # Trocar a imagem conta só a nova, e texto sem imagem continua livre.
    servicos.editar_texto(
        professor, segundo, titulo="T", imagem=_imagem(), imagem_descricao="Descrição"
    )
    servicos.criar_texto(professor, titulo="Sem imagem", texto="x")


def test_trocar_por_imagem_que_estoura_a_cota(monkeypatch, tmp_path):
    professor = criar_professor()
    texto = servicos.criar_texto(professor, titulo="T", texto="x")
    monkeypatch.setattr(servicos, "COTA_DE_IMAGENS", 1)
    with pytest.raises(servicos.ErroDeRegra):
        servicos.editar_texto(
            professor, texto, titulo="T", texto="x", imagem=_imagem(), imagem_descricao="d"
        )
    assert not _arquivos(tmp_path)
