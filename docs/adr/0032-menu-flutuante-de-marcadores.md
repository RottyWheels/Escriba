# ADR 0032: Menu flutuante de marcadores junto da seleção

- **Status:** Proposta (aguarda revisão do Edwu)
- **Data:** 2026-12-15
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0005, 0013, 0016, 0017, 0024

## Contexto

No sistema antigo, selecionar um trecho abria um menu pequeno junto da seleção para aplicar o marcador. No Escriba o professor selecionava o texto e precisava ir ao formulário "Novo marcador", na lateral, escolher o tipo e enviar. O Edwu pediu o comportamento antigo por ser mais prático. As escolhas abaixo foram feitas na implementação e ainda não foram revistas por ele.

## Decisão

**Menu junto da seleção, sem trocar o formulário.** Quando a seleção termina (soltar o mouse ou o dedo, ou uma tecla de seta ou Shift), aparece um menu com um botão por tipo de marcador, só com a sigla do tipo, e um comentário opcional. Escolher o tipo envia o formulário de marcador com o trecho já guardado. O formulário continua existindo, recolhido num `<details>` na coluna ("Marcar digitando o trecho" ou "Marcar digitando a área"), aprovado pelo Edwu em 16/12 por ter ficado repetido com o menu. Ele segue funcionando sem JavaScript, é o caminho de quem só usa o teclado sem seleção e a entrada por números no PDF (ADR 0016, RNF12), e volta aberto quando um marcador é recusado. Na coluna ficam em destaque a legenda e a lista de marcadores.

**Posição.** O menu usa `position: fixed`, centrado no trecho, acima dele quando couber e abaixo quando não. No toque ele prefere ficar abaixo, para não brigar com o menu do sistema. A posição é calculada por uma função pura testada (`posicionarMenu`) e aplicada por CSSOM, sem estilo inline (ADR 0017).

**Teclado e leitor de tela (ADR 0005).** O menu abre no fim da seleção, sem roubar o foco, e uma região `aria-live` avisa que ele abriu. **Alt+M** leva o foco ao primeiro tipo; as setas esquerda e direita trocam de botão; **Esc** fecha o menu e devolve a seleção. Um clique fora também fecha. O menu é um grupo rotulado ("Marcar o trecho selecionado"), e o nome acessível de cada botão traz a sigla e o nome do tipo por extenso ("GRA: Gramática"), porque o texto visível precisa fazer parte do nome (WCAG 2.5.3); o nome também aparece na dica do mouse (`title`). Alt+M foi escolhido por não conflitar com os atalhos conhecidos do NVDA e do navegador; se conflitar na prática, troca-se por outra tecla.

**Legenda na tela.** O Edwu pediu o menu só com as abreviações e a explicação em outra parte da tela. A tela de correção, em texto e em PDF, tem uma "Legenda dos marcadores" sempre visível, acima do cartão "Novo marcador", com a sigla na cor do tipo e o nome por extenso: o tipo nunca depende só da cor (RNF12).

**Comentário ao passar o mouse.** O Edwu pediu que o comentário do marcador apareça ao passar o mouse sobre a palavra marcada. Na redação em texto, na correção e no resultado do aluno, o trecho com comentário abre uma dica com o tipo e o comentário: com o mouse, com o foco no link do marcador (teclado) ou com um toque no trecho. Segundo o WCAG 1.4.13, Esc dispensa a dica sem mover o ponteiro ou o foco, o ponteiro pode ir até ela e ela fica até sair ou ser dispensada. A dica fica fora da folha, para não entrar nas posições da seleção, e abaixo do menu de marcadores, que tem prioridade. Ela é `aria-hidden`: o comentário já está na lista "Marcadores", para onde o link do trecho leva, e anunciá-lo também na dica faria o leitor de tela ler duas vezes.

**Também no PDF.** Depois de arrastar a área sobre a página, o menu aparece junto do retângulo.

**Sem alteração no servidor.** O menu só preenche e envia o formulário que já existe; as regras, a auditoria e os limites do ADR 0024 não mudam.

## Consequências

**Positivas**
- Marcar passa de selecionar, ir à lateral, escolher e enviar para selecionar e clicar no tipo.
- Quem não usa JavaScript, ou prefere digitar, não perde o caminho, mas precisa abrir o formulário recolhido.

**Negativas**
- A dica do comentário vale só para a redação em texto; as áreas do PDF continuam com o comentário na lista. O toque foi implementado, mas ainda não foi testado num aparelho.
- Mais um componente de interface a testar com leitor de tela: falta a verificação manual com o NVDA (ADR 0016).
- O menu depende de `selectionchange`, `pointerup` e `matchMedia`; em navegadores sem eles, vale o formulário da lateral.

**A decidir**
- A tecla do atalho (Alt+M) e se o menu deve abrir sozinho no toque ou só depois de um toque no trecho.
