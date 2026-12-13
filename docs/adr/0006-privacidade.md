# ADR 0006: Privacidade

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Transversal
- **Papel:** Complementar
- **Requisitos relacionados:** RNF13, RS03, RN04, RN12

## Contexto

O sistema guarda nome, matrícula, textos e notas de estudantes, que são dados pessoais protegidos pela LGPD (Lei 13.709/2018). O IFBA oferece cursos técnicos integrados ao ensino médio, então parte dos alunos pode ser menor de idade. RS03, RN04 e RN12 definem quem vê o quê; RNF13 exige coletar só o necessário, informar a finalidade e permitir a exclusão da conta.

## Decisão

O sistema coleta o mínimo de dados pessoais e os concentra em poucos lugares do modelo. A exclusão de conta é suportada de ponta a ponta.

## Consequências

**Positivas**

- Conformidade com a LGPD desde o início, sem retrabalho.
- Menos dados guardados, menos risco em caso de vazamento.

**Negativas**

- Exclusão de conta precisa decidir o que acontece com redações e correções já feitas.
- Política de privacidade a redigir e manter.

## Como medir (fitness functions)

- Inventário dos dados pessoais guardados e da finalidade de cada um.
- Nenhum dado de aluno visível a outro aluno.
- Exclusão de conta funcionando de ponta a ponta.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k

## Revisões

- 2026-12-12: o ECA Digital (Lei 15.211/2025) entra no contexto, ao lado da LGPD. Os dados de alunos adolescentes são tratados pelas hipóteses dos arts. 7 e 11 da LGPD, com prevalência do melhor interesse (Enunciado CD/ANPD nº 1/2023), sem consentimento dos pais; menores de 12 não têm conta. Toda conta de aluno nasce com os padrões mais protetivos, e uma avaliação de riscos com resumo público passa a ser mantida no repositório. Detalhes no ADR 0020; requisitos RNF13 e RNF15.
- 2026-12-13: o controlador dos dados é o responsável pelo projeto enquanto o Escriba for projeto pessoal; se uma escola adotar o sistema, ela passa a ser a controladora e ele, o operador. Pedidos sobre dados são respondidos em até 15 dias (LGPD, art. 19) (decisão do Edwu, ADR 0026).
