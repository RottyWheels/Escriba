# ADR 0010: Viabilidade (custo e prazo)

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Transversal
- **Papel:** Complementar (limite)
- **Requisitos relacionados:** RNF07; contexto de TCC

## Contexto

O sistema é gratuito para os usuários (RNF07) e será construído por uma pessoa dentro do prazo do TCC. Richards e Ford tratam viabilidade como característica: uma arquitetura correta que não fica pronta não serve.

## Decisão

Viabilidade funciona como limite para as outras nove características. Estilos que exigem mais infraestrutura e operação, como os distribuídos, só são escolhidos se o ganho justificar o custo.

## Consequências

**Positivas**

- Mantém o escopo compatível com o cronograma.
- Hospedagem barata ou gratuita.

**Negativas**

- Algumas qualidades (escalabilidade, elasticidade) ficam deliberadamente em segundo plano.

## Como medir (fitness functions)

- Hospedagem dentro do orçamento disponível.
- Entregas parciais funcionando a cada etapa do cronograma.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k
