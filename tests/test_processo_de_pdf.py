"""O processo filho do PDF quando as bibliotecas não estão no Python dele."""

import logging
import subprocess
import sys
import venv

from escriba.redacoes import pdf

from . import pdfs


def test_filho_acha_as_bibliotecas_que_so_o_site_enxerga(monkeypatch, tmp_path):
    """Como na Vercel: o interpretador do filho não tem o pikepdf instalado."""
    venv.create(tmp_path, with_pip=False, symlinks=True)
    python = str(tmp_path / "bin" / "python")
    sem_pikepdf = subprocess.run([python, "-I", "-c", "import pikepdf"], capture_output=True)  # noqa: S603
    assert sem_pikepdf.returncode != 0
    monkeypatch.setattr(sys, "executable", python)

    limpo = pdf.sanitizar(pdfs.simples())
    assert limpo.paginas == 1
    area = {"pagina": 1, "x": 0.1, "y": 0.1, "largura": 0.2, "altura": 0.1}
    marcado = pdf.desenhar(limpo.conteudo, [area | {"cor": "#ff0000", "rotulo": "1"}])
    assert marcado.startswith(pdf.ASSINATURA)


def test_log_da_falha_nao_leva_a_mensagem_da_excecao(caplog):
    resultado = subprocess.CompletedProcess(
        [], 1, b"", b"Traceback (most recent call last):\nValueError: texto do aluno\n"
    )
    with caplog.at_level(logging.ERROR, logger=pdf.logger.name):
        pdf._registrar_falha(resultado)
    assert "ValueError" in caplog.text
    assert "texto do aluno" not in caplog.text


def test_log_diz_qual_biblioteca_faltou(caplog):
    resultado = subprocess.CompletedProcess(
        [], 1, b"", b"ModuleNotFoundError: No module named 'pikepdf'\n"
    )
    with caplog.at_level(logging.ERROR, logger=pdf.logger.name):
        pdf._registrar_falha(resultado)
    assert "No module named 'pikepdf'" in caplog.text
