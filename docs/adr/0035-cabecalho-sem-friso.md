# ADR 0035: Cabeçalho sem o friso

- **Status:** Aceita (pedida pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0013, 0029

## Contexto

O ADR 0029 colocou um friso no topo de todas as telas: uma faixa decorativa de 6px com as cores de pigmento, escondida do leitor de tela. Ao ver as telas, o Edwu pediu para tirar.

## Decisão

O cabeçalho fica sem o friso. Este ADR revê só o item 2 do ADR 0029; o resto da identidade visual continua valendo.

## Consequências

- O friso sai do `base.html` e do `app.css`. As cores de pigmento continuam no tema, porque são usadas em outros lugares.
