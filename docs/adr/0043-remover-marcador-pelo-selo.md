# ADR 0043: Marcadores sem a lista, com o comentário e o remover no selo

- **Status:** Aceito (aprovado pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0005, 0016, 0024, 0032

## Contexto

O Edwu pediu para tirar a lista "Marcadores (N)" da coluna direita da tela de correção e, em seguida, também a de baixo da redação na tela de resultado. O comentário já aparece na dica do trecho marcado (ADR 0032), mas a lista fazia mais três coisas: tinha o único botão de remover, era onde o leitor de tela lia os comentários e era o único lugar com o comentário de uma área marcada no PDF.

## Decisão

- Na coluna fica só a legenda.
- O selo do marcador no texto (por exemplo "1 ORT") e a área marcada no PDF viram botões que abrem um painel com o tipo, o trecho ou a página, o comentário, "Remover" e "Fechar". O painel usa o atributo `popover` do navegador: abre com clique, toque, Enter ou Espaço e fecha com Esc ou com um clique fora. O script só o posiciona junto de quem o abriu.
- A lista continua no HTML, fora da vista (`sr-only`) e sem botões, para o leitor de tela seguir com todos os comentários num lugar só. No PDF sem JavaScript, ela aparece num `<noscript>`, com o botão de remover.
- Depois de marcar ou remover, a página volta na seção da redação.
- O resultado do aluno segue o mesmo desenho: o selo ou a área abre o painel, sem o "Remover", e a lista fica só para o leitor de tela.

## Alternativas consideradas

- **Botão de remover dentro da dica do mouse.** A dica some ao sair com o ponteiro e é `aria-hidden`; uma ação dentro dela ficaria ruim pelo teclado e invisível ao leitor de tela.
- **Tirar a lista também do HTML.** O leitor de tela passaria a abrir marcador por marcador para ouvir os comentários.

## Consequências

- A tela fica mais limpa e o remover fica junto do que será removido.
- Remover passa de um clique para dois (abrir o selo e remover), e é menos evidente; a instrução acima da redação diz como fazer.
- Editar um marcador continua não existindo: para mudar o comentário, remove-se e marca-se de novo.
- Falta a verificação manual com o NVDA (ADR 0016).

## Revisões

- 25/12/2026: na tela de resultado, a lista de marcadores voltou a ficar visível, ao lado do texto (ADR 0072).
