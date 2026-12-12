# ADR 0001: Segurança (autenticação e autorização) como característica motora

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Transversal
- **Papel:** Motora (1 de 3)
- **Requisitos relacionados:** RNF04, RNF08, RS03, RS04, RS05, RS07, RN12, RN13, RN15

## Contexto

As falhas graves do sistema antigo foram todas de segurança: faltava checagem de dono nas views, o aluno conseguia alterar a própria nota por requisição direta e havia XSS armazenado nas marcações. Richards e Ford separam autenticação (quem é o usuário) de autorização (o que ele pode fazer). No RedaWrite o problema real foi a autorização (RS03, RS04, RN12, RN13, RN15); autenticação e proteção da entrada aparecem em RNF04, RNF08, RS05 e RS07.

## Decisão

Segurança é uma das três características motoras do RedaWrite. A arquitetura deve ter autorização centralizada em uma camada única, aplicada no servidor a toda operação, nunca espalhada pelas telas. Toda entrada do professor (comentários e marcações) é tratada como texto: sanitizada na entrada e escapada na exibição.

## Consequências

**Positivas**

- Cada regra de acesso fica em um só lugar e pode ser testada isoladamente.
- Fecha as classes de falha encontradas no sistema antigo.

**Negativas**

- Toda rota nova precisa declarar sua regra de acesso, o que custa um pouco mais de código.
- A interface não pode ser usada como forma de controle de acesso.

## Como medir (fitness functions)

- Testes automáticos tentam cada rota com um usuário de outra turma, com um aluno e com um professor pendente, esperando recusa.
- Varredura de XSS nos campos de comentário e marcação.
- Zero segredos no repositório.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k
