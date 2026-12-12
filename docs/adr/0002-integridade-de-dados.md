# ADR 0002: Integridade de dados (confiabilidade) como característica motora

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Operacional
- **Papel:** Motora (2 de 3)
- **Requisitos relacionados:** RN05, RN06, RN08, RN09, RN11, RN14, RS01, RS02, RS06, RS08

## Contexto

Nota, prazo e correção são os dados que alunos e professores levam a sério, e o sistema antigo os perdia: o reenvio apagava a correção e excluir um texto motivador apagava todos. As regras exigem uma redação por aluno por atividade (RN06), notas só entre os seis valores do ENEM (RN08), soma calculada pelo sistema (RN09), uma correção por redação (RN11) e prazo validado no servidor (RS01). O catálogo de Richards e Ford não tem um item com esse nome; a característica mais próxima é confiabilidade, aqui no sentido de nunca gravar um estado que viole as regras.

## Decisão

Integridade de dados é uma das três características motoras. As regras de negócio são garantidas no modelo de domínio e no banco de dados (restrições de unicidade e de valores, transações), e não só na interface.

## Consequências

**Positivas**

- Nenhuma requisição direta consegue gravar estado inválido.
- As regras ficam explícitas no modelo, o que ajuda a testabilidade.

**Negativas**

- Exige um banco com suporte a transações e restrições, o que limita opções de armazenamento.
- Mudanças de regra pedem migração de banco além de código.

## Como medir (fitness functions)

- Restrições no banco (unicidade, valores válidos) para RN06, RN08 e RN11.
- Testes que tentam violar cada regra RN05–RN14 por requisição direta.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k
