"""O arquivo grande demais é recusado no navegador, antes do envio (ADR 0060)."""

import pytest
from playwright.sync_api import expect
from tests.fabricas import SENHA, criar_professor

from escriba.atividades.servicos import TAMANHO_MAXIMO_IMAGEM

from .conftest import criar_com_totp, entrar, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def test_imagem_grande_demais_nao_sai_do_navegador(site, tmp_path):
    page = site.page
    professor, segredo = criar_com_totp(criar_professor)
    grande = tmp_path / "grande.png"
    grande.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * TAMANHO_MAXIMO_IMAGEM)
    pequena = tmp_path / "pequena.png"
    pequena.write_bytes(b"\x89PNG\r\n\x1a\n")

    entrar(site, professor.email, SENHA, segredo)
    page.wait_for_url(f"{site.url}/atividades/")
    site("/atividades/nova/tema/")
    campo = page.locator("input[type=file]")

    campo.set_input_files(grande)
    expect(page.get_by_role("alert")).to_have_text(
        "A imagem tem 5,1 MB e o limite é 5 MB. Escolha um arquivo menor."
    )
    expect(campo).to_have_value("")
    expect(campo).to_have_attribute("aria-invalid", "true")
    verificar_acessibilidade(page, "imagem grande demais")

    campo.set_input_files(pequena)
    expect(page.get_by_role("alert")).to_have_text("")
    expect(campo).not_to_have_attribute("aria-invalid", "true")
