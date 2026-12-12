# ADR 0008: Extensibilidade

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Estrutural
- **Papel:** Complementar
- **Requisitos relacionados:** RF24, RS06, RNF05

## Contexto

O artigo já prevê novos marcadores, como estrutura e argumentação (RF24), e o uso em outros campi (RNF05). Se cada marcador for um registro com tipo (RS06), um tipo novo entra sem mudar a tela de correção.

## Decisão

O tipo de marcador é tratado como dado, não como código fixo. O campus faz parte do modelo, mesmo que exista um só.

## Consequências

**Positivas**

- Novos marcadores entram sem reescrever a correção.
- Expansão para outros campi sem mudar o modelo.

**Negativas**

- Um pouco mais de modelagem do que a primeira versão precisa.

## Como medir (fitness functions)

- Um novo tipo de marcador entra com alteração só de cadastro e de estilo, sem mudar a lógica de correção.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k
