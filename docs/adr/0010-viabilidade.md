# ADR 0010: Viabilidade (custo e esforço)

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Transversal
- **Papel:** Complementar (limite)
- **Requisitos relacionados:** RNF07; projeto pessoal

## Contexto

O sistema é gratuito para os usuários (RNF07) e é construído e operado por uma pessoa, como projeto pessoal, sem prazo fixo mas com tempo e dinheiro limitados. Richards e Ford tratam viabilidade como característica: uma arquitetura correta que uma pessoa não consegue construir e manter não serve.

## Decisão

Viabilidade funciona como limite para as outras nove características. Estilos que exigem mais infraestrutura e operação, como os distribuídos, só são escolhidos se o ganho justificar o custo.

## Consequências

**Positivas**

- Mantém o escopo compatível com o tempo de uma pessoa.
- Hospedagem barata ou gratuita.

**Negativas**

- Algumas qualidades (escalabilidade, elasticidade) ficam deliberadamente em segundo plano.

## Como medir (fitness functions)

- Hospedagem dentro do orçamento disponível.
- Entregas parciais funcionando a cada etapa.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k

## Revisões

- 2026-12-12: o TCC já foi entregue e a reformulação é um projeto pessoal, sem prazo; a menção ao prazo do TCC foi retirada. O título passou de "custo e prazo" para "custo e esforço".
