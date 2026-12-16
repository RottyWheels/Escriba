# ADR 0032: Menu flutuante de marcadores junto da seleção

- **Status:** Aceita (aprovada pelo Edwu em 16/12/2026)
- **Data:** 2026-12-15
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0005, 0013, 0016, 0017, 0024

## Contexto

No sistema antigo, selecionar um trecho abria um menu pequeno junto da seleção para aplicar o marcador. No Escriba o professor selecionava o texto e precisava ir ao formulário "Novo marcador", na lateral, escolher o tipo e enviar. O Edwu pediu o comportamento antigo por ser mais prático. As escolhas abaixo foram feitas na implementação e aprovadas por ele em 16/12/2026.

## Decisão

**Menu junto da seleção, sem formulário à parte.** Quando a seleção termina, aparece um menu com um botão por tipo de marcador, só com a sigla do tipo, e um comentário opcional. O menu é o próprio formulário de marcador: os campos do trecho ou da área ficam escondidos nele e cada tipo é um botão de envio. O cartão "Novo marcador" da lateral foi removido por ter ficado repetido (decisão do Edwu em 16/12, depois de ver a alternativa de deixá-lo recolhido). Na coluna ficam a legenda e a lista de marcadores.

**Marcar pelo teclado (ADR 0016).** Sem o formulário, o caminho por teclado é o próprio conteúdo. No texto, a redação recebe o foco: as setas esquerda e direita escolhem uma palavra, Shift com as setas estende o trecho e Enter abre o menu com o foco nos tipos. Uma seleção feita de outro jeito (mouse, navegação por cursor, leitor de tela) abre o mesmo menu, com Alt+M para entrar nele. No PDF, cada página recebe o foco: as setas movem uma área, Shift com as setas muda o tamanho, Enter abre o menu e Esc desiste. A área é anunciada por `aria-live`.

**Posição.** O menu usa `position: fixed`, centrado no trecho, acima dele quando couber e abaixo quando não. No toque ele prefere ficar abaixo, para não brigar com o menu do sistema. A posição é calculada por uma função pura testada (`posicionarMenu`) e aplicada por CSSOM, sem estilo inline (ADR 0017).

**Teclado e leitor de tela (ADR 0005).** O menu abre no fim da seleção, sem roubar o foco, e uma região `aria-live` avisa que ele abriu. **Alt+M** leva o foco ao primeiro tipo; as setas esquerda e direita trocam de botão; **Esc** fecha o menu e devolve a seleção. Um clique fora também fecha. O menu é um grupo rotulado ("Marcar o trecho selecionado"), e o nome acessível de cada botão traz a sigla e o nome do tipo por extenso ("GRA: Gramática"), porque o texto visível precisa fazer parte do nome (WCAG 2.5.3); o nome também aparece na dica do mouse (`title`). Alt+M foi escolhido por não conflitar com os atalhos conhecidos do NVDA e do navegador; se conflitar na prática, troca-se por outra tecla.

**Legenda na tela.** O Edwu pediu o menu só com as abreviações e a explicação em outra parte da tela. A tela de correção, em texto e em PDF, tem uma "Legenda dos marcadores" sempre visível, acima do cartão "Novo marcador", com a sigla na cor do tipo e o nome por extenso: o tipo nunca depende só da cor (RNF12).

**Comentário ao passar o mouse.** O Edwu pediu que o comentário do marcador apareça ao passar o mouse sobre a palavra marcada. Na redação em texto, na correção e no resultado do aluno, o trecho com comentário abre uma dica com o tipo e o comentário: com o mouse, com o foco no link do marcador (teclado) ou com um toque no trecho. Segundo o WCAG 1.4.13, Esc dispensa a dica sem mover o ponteiro ou o foco, o ponteiro pode ir até ela e ela fica até sair ou ser dispensada. A dica fica fora da folha, para não entrar nas posições da seleção, e abaixo do menu de marcadores, que tem prioridade. Ela é `aria-hidden`: o comentário já está na lista "Marcadores", para onde o link do trecho leva, e anunciá-lo também na dica faria o leitor de tela ler duas vezes.

**Também no PDF.** Depois de arrastar a área sobre a página, o menu aparece junto do retângulo.

**Quase nada muda no servidor.** O endpoint de marcar é o mesmo, com as mesmas regras, auditoria e limites do ADR 0024, e continua aceitando trecho e ocorrência digitados. Só o redirecionamento de um marcador recusado deixou de ter âncora, para a página voltar no topo, onde a mensagem de erro aparece.

## Consequências

**Positivas**
- Marcar passa de selecionar, ir à lateral, escolher e enviar para selecionar e clicar no tipo.
- Uma forma só de marcar na tela, no texto e no PDF.

**Negativas**
- A dica do comentário vale só para a redação em texto; as áreas do PDF continuam com o comentário na lista. O toque foi implementado, mas ainda não foi testado num aparelho.
- Mais um componente de interface a testar com leitor de tela: falta a verificação manual com o NVDA (ADR 0016).
- **Marcar passa a exigir JavaScript.** Sem ele, a tela avisa e continua servindo para ler, dar as notas e remover marcadores. O ADR 0016 previa marcar sem JavaScript; essa parte fica revista aqui.
- Marcar pelo número da ocorrência ou pelas porcentagens digitadas deixou de existir na tela. Quem usa leitor de tela depende do modo de foco (as setas na redação ou na página) ou da seleção do próprio leitor; falta validar com o NVDA.

**Decidido na revisão (16/12/2026)**
- O atalho fica Alt+M, o menu abre sozinho só ao fim da seleção e, no toque, prefere ficar abaixo do trecho.
