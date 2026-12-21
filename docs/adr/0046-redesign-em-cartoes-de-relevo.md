# ADR 0046: Redesign visual em cartões de relevo

- **Status:** Aceita (redesign aprovado e pedido pelo Edwu em 21/12/2026)
- **Data:** 2026-12-21
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0022, 0029, 0035

## Contexto

O Edwu pediu um redesign completo do site, com cartões e elementos visuais no estilo de relevo egípcio criados na exploração com o Thot. A prévia foi feita num artefato e aprovada. Em seguida ele pediu duas retiradas: o mascote e o friso colorido no topo da página. Este ADR aplica o redesign no sistema.

## Decisão

1. **Cartão de relevo:** cartões, fichas, tabelas, listas de itens, a abertura da página inicial e a folha da redação ganham borda de tinta de 3px, cantos de 10px e sombra dura de 4px. Cartões e fichas têm também moldura dupla (anel de papiro escuro e fio azul-egípcio por dentro).
2. **Botões:** borda de tinta e sombra dura. Afundam 1px ao passar o mouse e 4px ao pressionar. O botão de perigo mantém a borda e a sombra em vinho (ADR 0035).
3. **Campos:** borda de tinta de 3px e leve sombra interna. O erro continua em vinho, com a mensagem escrita.
4. **Avisos e etiquetas:** aviso com borda de tinta e faixa lateral de 12px na cor do tipo; etiqueta com borda de tinta e fundo do tipo. Ícone e forma continuam, então a cor nunca é o único sinal.
5. **Moldura:** cabeçalho com borda de tinta e um fio azul-egípcio logo abaixo (decorativo, sem relação com o friso do ADR 0029). Rodapé com borda de tinta. A página atual na navegação vira uma aba em relevo, com borda, sombra e sublinhado grosso na rubrica.
6. **Tipografia e fundo:** títulos de página em Literata 700, maiores e com espaçamento fechado. Fundo com grão de papel, em imagem de fundo do `body`, sem camada por cima do texto.
7. **Fora do redesign:** o mascote Thot (nenhuma ilustração entra nas telas) e o friso colorido do topo (ADR 0035 continua valendo). Nenhum texto, rota ou marcação mudou. Os marcadores de correção ficam como estão (ADR 0018, 0024 e 0043).

## Consequências

- Todas as telas mudam de visual só pelo CSS (`static_src/css/app.css`), porque usam os componentes e as classes do design system.
- Contraste conferido: texto das etiquetas sobre os fundos de tipo fica entre 4,7:1 e 6,6:1. Foco, alvos de 44px e `prefers-reduced-motion` continuam.
- Os cartões ocupam um pouco mais de espaço por causa da borda e do anel interno.
