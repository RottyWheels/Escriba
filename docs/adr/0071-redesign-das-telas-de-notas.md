# ADR 0071: Redesign das telas de notas

- **Status:** Aceita (o Edwu aprovou o protótipo em 25/12/2026)
- **Data:** 2026-12-25
- **Tipo:** Produto e implementação
- **Decisões relacionadas:** ADR 0017, 0043, 0044, 0045, 0054, 0070

## Contexto

As telas de notas (evolução do aluno, redação corrigida e notas do professor) eram uma
pilha de fichas e tabelas. O Edwu pediu um redesign e aprovou um protótipo.

## Decisão

1. **Nota principal primeiro.** A evolução abre com a última nota; a redação corrigida, com
   a nota final, o comentário geral e, para o autor, a diferença para a redação anterior.
2. **Gráfico.** Continua em SVG do servidor, sem biblioteca, agora sem `viewBox` (posições em
   porcentagem) e com a linha da média. Os pontos têm nome acessível; com JavaScript viram
   botões que mostram o detalhe. Sem JavaScript, o ponto do aluno leva à correção. A tabela
   fica logo abaixo, recolhida em "Ver em tabela".
3. **Competências em blocos** de 40 pontos, que são os níveis do ENEM. A evolução do aluno
   mostra o texto do próximo nível da grade (ADR 0054) para a competência mais fraca da
   última correção.
4. **Comentários ao lado do texto** na redação corrigida, com botões para ver só um tipo de
   marcação. O filtro é por tipo de marcador, e não por competência, porque o marcador não
   guarda competência.
5. **Professor:** quatro números no alto (com as redações a corrigir), competências e
   distribuição lado a lado, e a tabela de alunos com o fundo mais forte quanto maior a
   nota, busca e ordenação. A nota continua escrita em cada célula.

## Alternativas consideradas

- **Ligar cada tipo de marcador a uma competência.** Seria uma regra nova de correção, que
  o professor não informa hoje.
- **Biblioteca de gráficos.** Recusada pelos motivos do ADR 0044.

## Consequências

- Revê o ADR 0043 na tela de resultado: a lista de marcadores volta a ficar visível. Na tela
  de correção do professor nada muda.
- Revê os itens 2 e 6 do ADR 0044 e o desenho do ADR 0070: competências e distribuição
  deixam de ser tabelas. As contas não mudam.
- Sem JavaScript não há filtro, busca nem ordenação; o conteúdo continua todo na página.
- Falta a conferência com o NVDA.
