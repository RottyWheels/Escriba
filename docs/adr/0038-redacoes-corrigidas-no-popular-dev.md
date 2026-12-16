# ADR 0038: Redações corrigidas no popular_dev

- **Status:** Aceita (aprovada pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0011, 0018, 0024

## Contexto

O Edwu pediu que o `popular_dev` crie também redações já corrigidas, com notas, marcadores e correção publicada, mantendo algumas por corrigir. Duas regras atrapalham: os serviços só aceitam envio antes do prazo e correção depois dele (RN05 e RN10), e o comando ficava em `redacoes`, que está abaixo de `correcao` nas camadas do monólito.

## Decisão

1. O comando cria uma segunda atividade, já encerrada. Ela e os envios dos alunos são feitos pelos serviços de sempre, com `django.utils.timezone.now` substituído por uma data 21 dias atrás (`unittest.mock`). A correção roda depois, com o relógio normal.
2. O comando passa para o módulo `denuncias`, a camada acima de `correcao`. Ele não pode ficar em `correcao`, que não importa `atividades` (ADR 0018).
3. `correcao.servicos` ganha `tipos_de_marcador()`, para o comando escolher o tipo sem importar os modelos do módulo.

## Alternativas descartadas

- Gravar as linhas direto no banco: pularia as regras e a auditoria, que são o motivo de o comando usar os serviços.
- Dar aos serviços um parâmetro `agora`: mudaria código de produção só para atender um comando de desenvolvimento.

## Consequências

- O relógio recuado só existe dentro do comando, que só roda com DEBUG ligado. A atividade encerrada, as redações dela e os eventos gerados nesse trecho ficam com data de 21 dias atrás.
- O nome e o uso do comando não mudam.
