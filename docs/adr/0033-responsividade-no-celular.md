# ADR 0033: Menu, listagens e marcação do PDF no celular

- **Status:** Aceita (aprovada pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0005, 0013, 0016, 0017, 0029, 0032

## Contexto

O ADR 0005 pede uma interface responsiva, com as telas principais funcionando em 360 px. A revisão das telas em 360, 768 e 1280 px achou correções diretas (textos e campos que vazavam para o lado) e três pontos em que havia mais de uma saída: o menu ocupava de 175 a 223 px de altura no celular, as listagens quebravam o texto letra por letra, e arrastar o dedo sobre a página do PDF não rolava a tela, porque o gesto estava reservado para marcar, inclusive no resultado do aluno. As três escolhas abaixo foram propostas com alternativas e aprovadas pelo Edwu antes da implementação.

## Decisão

**Menu atrás de um botão abaixo de 768 px.** Para quem está logado, a navegação principal abre por um botão "Menu". É um `popover` nativo do navegador: não precisa de JavaScript nem de exceção na CSP (ADR 0017), fecha com Esc e com um toque fora. A partir de 768 px a navegação continua em linha. Quem não está logado só tem dois links, que cabem sem o botão. Alternativa descartada: deixar o menu quebrado em três ou quatro linhas.

**Listagens em cartões abaixo de 768 px.** As tabelas de listagem (redações, atividades, turmas, professores pendentes, alunos e denúncias) levam a classe `tabela--cartoes`: cada linha vira um cartão e o nome da coluna aparece antes do valor, a partir de `data-rotulo`. O HTML continua sendo uma tabela, com os `role` explícitos para o leitor de tela. A tabela de notas tem duas colunas, cabe em 360 px e fica como está. Alternativa descartada: rolagem horizontal, que esconde o status e as ações.

**No toque, o PDF só marca com o modo ligado.** Por padrão o dedo rola e dá zoom na página. Na correção, em aparelhos com tela de toque aparece o botão "Marcar área" (`aria-pressed`); só com ele ligado o arrasto do dedo desenha a área. No resultado do aluno não há modo: o dedo sempre rola. Mouse e teclado continuam como no ADR 0032. Alternativa descartada: liberar a rolagem só no resultado, que deixaria o professor preso ao passar por cima do PDF.

## Consequências

**Positivas**
- O cabeçalho no celular fica numa linha só.
- O aluno consegue ler o PDF corrigido no celular rolando e dando zoom.

**Negativas**
- O menu no celular pede um toque a mais.
- Uma listagem nova precisa de `tabela--cartoes`, dos `role` e do `data-rotulo` em cada célula.
- Marcar o PDF com o dedo pede ligar o modo antes. Os gestos foram testados no Chromium com toque emulado; falta testar num aparelho.

## Como medir

- `e2e/test_responsividade.py`: telas sem rolagem horizontal em 360 px, menu, listagem em cartões e rolagem sobre o PDF com o modo desligado e ligado.
