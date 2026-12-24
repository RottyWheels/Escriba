"""Tamanho mínimo de texto: 14px (ADR 0063)."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent / "src/escriba"


def test_nenhum_texto_abaixo_de_14px():
    arquivos = [RAIZ / "static_src/css/app.css", *RAIZ.rglob("templates/**/*.html")]
    pequenos = []
    for arquivo in arquivos:
        texto = arquivo.read_text(encoding="utf-8")
        # "font: 700 12px/16px" (atalho) e "font-size: 12px"; "text-xs" são 12px no Tailwind.
        for achado in re.finditer(r"font(?:-size)?:[^;\"}]*?(?<![\d./])(\d+(?:\.\d+)?)px", texto):
            if float(achado[1]) < 14:
                pequenos.append(f"{arquivo.name}: {achado[0]}")
        classes = re.findall(r"\btext-(?:xs\b|\[1[0-3]px\])", texto)
        pequenos += [f"{arquivo.name}: {classe}" for classe in classes]
    assert not pequenos
