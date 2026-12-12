# ADR 0003: Testabilidade como característica motora

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Estrutural
- **Papel:** Motora (3 de 3)
- **Requisitos relacionados:** RNF10, RS01–RS04

## Contexto

O sistema antigo não tinha nenhum teste, e RNF10 exige cobrir prazo, permissão e nota. Segurança e integridade de dados só podem ser comprovadas por teste, então testabilidade é a característica que dá garantia às outras duas.

## Decisão

Testabilidade é uma das três características motoras. As regras de negócio ficam separadas da interface e do banco, para que sejam testadas sem navegador, e a suíte de testes roda a cada mudança.

## Consequências

**Positivas**

- Regressões em prazo, permissão e nota aparecem antes de chegar à produção.
- Serve de evidência de que as falhas do sistema antigo não se repetem.

**Negativas**

- Mais código a escrever e manter.
- A separação em camadas pede mais disciplina desde o início.

## Como medir (fitness functions)

- Cobertura das regras RN05–RN15 e RS01–RS04 por testes automatizados.
- Suíte executada automaticamente a cada mudança.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k

## Revisões

- 2026-12-12: o TCC já foi entregue e a reformulação é um projeto pessoal, sem prazo; a menção ao prazo do TCC foi retirada.
