# ADR 0005: Usabilidade e acessibilidade

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Transversal
- **Papel:** Complementar
- **Requisitos relacionados:** RNF01, RNF02, RNF03, RNF12, RF11, RF17, RF26, RF27

## Contexto

O artigo avalia o sistema pela facilidade de uso (§4.3), RNF03 exige uso sem treinamento e RNF01 e RNF02 exigem navegador e celular. A tela de correção é a mais exigente: marcadores, comentários e notas na mesma página (RF21–RF27). RNF12 exige WCAG 2.1 nível AA e proíbe marcadores identificados só pela cor, já que os marcadores vermelho e azul (RF21, RF22) excluem quem não distingue cores.

## Decisão

A interface é responsiva, segue a WCAG 2.1 nível AA nas telas de envio, correção e resultado, e cada marcador tem identificação além da cor (ícone, padrão ou rótulo). A tela de correção salva marcações sem recarregar a página.

## Consequências

**Positivas**

- O sistema atende alunos com deficiência visual ou motora.
- Uso no celular sem versão separada.

**Negativas**

- Componentes de marcação de texto acessíveis são mais trabalhosos.
- Testes de acessibilidade entram na rotina.

## Como medir (fitness functions)

- Teste com professores e alunos usando as notas de facilidade do artigo.
- Telas principais funcionando numa largura de 360 px.
- Verificação automática WCAG 2.1 AA nas telas de envio e resultado.
- Cada marcador identificável sem depender da cor.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k

## Revisões

- 2026-12-12: pelo ECA Digital (art. 8, IV e art. 18, §2; ADR 0020), a interface não usa recursos de uso compulsivo nem padrões enganosos: sem rankings públicos, sequências de dias, notificações de engajamento ou rolagem infinita, e sem caminhos que empurrem o aluno para configurações menos protetivas. Política de privacidade, termos e resumo da avaliação de riscos ficam numa página pública, em linguagem para adolescentes (RNF15).
