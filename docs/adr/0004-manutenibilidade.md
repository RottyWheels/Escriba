# ADR 0004: Manutenibilidade

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Estrutural
- **Papel:** Complementar
- **Requisitos relacionados:** RNF06, RNF11, RS07

## Contexto

O sistema antigo ficou preso em uma versão de framework sem suporte (RNF11) e com código difícil de corrigir. Como é um TCC que outra pessoa pode continuar, o código precisa ser legível e dividido por responsabilidade. Trocar de banco sem mudar o modelo (RNF06) também é manutenção.

## Decisão

O código é organizado em módulos com fronteiras claras (contas, atividades, redações, correção). O acesso a dados fica isolado em uma camada que esconde o banco escolhido. As dependências ficam dentro da janela de suporte de segurança.

## Consequências

**Positivas**

- Outra pessoa consegue continuar o projeto.
- A troca de banco não afeta as regras de negócio.

**Negativas**

- A camada de acesso a dados acrescenta uma indireção.
- Atualizar dependências vira tarefa recorrente.

## Como medir (fitness functions)

- Dependências dentro da janela de suporte de segurança.
- Nenhuma dependência circular entre módulos.
- A suíte de testes passa com dois bancos diferentes.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k
