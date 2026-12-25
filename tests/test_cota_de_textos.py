"""Cota de imagens dos textos de cada professor (ADR 0068 e 0071)."""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from escriba.atividades import servicos

from .fabricas import criar_professor, criar_turma
from .imagens import png
from .regras import erro_de_regra

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def _arquivos(tmp_path):
    return [p for p in tmp_path.rglob("*") if p.is_file()]


def _atividade(professor, *, imagem=True):
    bloco = servicos.DadosDeTexto(
        titulo="T",
        texto="x",
        imagem=SimpleUploadedFile("i.png", png()) if imagem else None,
        imagem_descricao="Descrição",
    )
    return servicos.criar_atividade(
        professor,
        categoria="outros",
        tema="Tema",
        inicio_em=None,
        prazo_em=timezone.now() + timedelta(days=1),
        turmas=[criar_turma(professor)],
        textos=[bloco],
    )


def test_limite_de_imagens(monkeypatch, tmp_path):
    professor = criar_professor()
    primeira = _atividade(professor)
    texto = primeira.textos_em_ordem().get()
    monkeypatch.setattr(servicos, "COTA_DE_IMAGENS", texto.imagem_tamanho * 2)
    _atividade(professor)
    with erro_de_regra("cota_de_imagens"):
        _atividade(professor)
    assert len(_arquivos(tmp_path)) == 2
    # Texto sem imagem continua livre, e o limite é de cada professor.
    _atividade(professor, imagem=False)
    _atividade(criar_professor())
