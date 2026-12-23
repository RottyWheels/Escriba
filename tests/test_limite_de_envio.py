"""Limites de tamanho dos envios (ADR 0060)."""

from django.urls import reverse

from escriba.atividades.formularios import FormularioDeTexto
from escriba.atividades.servicos import TAMANHO_MAXIMO_IMAGEM
from escriba.redacoes.formularios import FormularioDeRedacao
from escriba.redacoes.pdf import TAMANHO_MAXIMO_PDF


def _atributo(formulario, campo, nome):
    return formulario.fields[campo].widget.attrs[nome]


def test_os_campos_de_arquivo_levam_o_limite_do_servidor_para_a_tela():
    assert _atributo(FormularioDeRedacao(), "arquivo", "data-limite-bytes") == TAMANHO_MAXIMO_PDF
    assert _atributo(FormularioDeTexto(), "imagem", "data-limite-bytes") == TAMANHO_MAXIMO_IMAGEM


def test_o_teto_da_requisicao_cabe_o_maior_arquivo(settings):
    assert max(TAMANHO_MAXIMO_PDF, TAMANHO_MAXIMO_IMAGEM) < settings.LIMITE_DA_REQUISICAO


def test_requisicao_acima_do_teto_recebe_413(client, settings):
    settings.LIMITE_DA_REQUISICAO = 100
    resposta = client.post(reverse("inicio"), {"campo": "x" * 200})
    assert resposta.status_code == 413
    assert "Arquivo grande demais" in resposta.content.decode()
