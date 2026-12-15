"""Imagens de verdade para os testes (ADR 0030: o envio regrava a imagem)."""

import io

from PIL import Image


def _gravar(imagem: Image.Image, formato: str, **opcoes) -> bytes:
    saida = io.BytesIO()
    imagem.save(saida, format=formato, **opcoes)
    return saida.getvalue()


def png(tamanho=(4, 2)) -> bytes:
    return _gravar(Image.new("RGB", tamanho, (200, 30, 30)), "PNG")


def jpeg(tamanho=(4, 2), exif=None, **opcoes) -> bytes:
    return _gravar(
        Image.new("RGB", tamanho, (30, 200, 30)),
        "JPEG",
        **({"exif": exif} if exif else {}),
        **opcoes,
    )


def webp(tamanho=(4, 2)) -> bytes:
    return _gravar(Image.new("RGB", tamanho, (30, 30, 200)), "WEBP")


def exif_com(orientacao=1, descricao="Rua Tal, 123") -> bytes:
    """EXIF com a orientação e um texto que não pode sobrar na imagem guardada."""
    exif = Image.Exif()
    exif[0x0112] = orientacao  # Orientation
    exif[0x010E] = descricao  # ImageDescription
    return exif.tobytes()
