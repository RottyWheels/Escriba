# ADR 0009: Disponibilidade

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Operacional
- **Papel:** Complementar (implícita)
- **Requisitos relacionados:** Implícita; RN05, RF15, RF16

## Contexto

Nenhum requisito cita disponibilidade; Richards e Ford a chamam de característica implícita. Ela importa porque o envio só vale dentro do prazo (RN05): o sistema fora do ar perto do término faz o aluno perder a atividade. A carga é de um campus e se concentra nas últimas horas antes do prazo.

## Decisão

O sistema não busca alta disponibilidade com redundância cara. Busca implantação estável e backup diário com restauração testada.

## Consequências

**Positivas**

- Custo baixo, compatível com a viabilidade.

**Negativas**

- Uma falha perto do prazo ainda pode exigir que o professor estenda o prazo manualmente.

## Como medir (fitness functions)

- Sistema no ar nas 24 horas antes de cada prazo.
- Backup diário do banco com restauração testada.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k
