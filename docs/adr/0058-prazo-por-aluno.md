# ADR 0058: Prazo estendido para um aluno

- **Status:** Aceita (o Edwu delegou estas escolhas em 22/12/2026)
- **Data:** 2026-12-22
- **Tipo:** Dados e regras de acesso
- **Decisões relacionadas:** ADR 0017, 0018, 0047, 0049, 0050, 0051

## Contexto

O prazo era um só por atividade. Para dar mais tempo a um aluno (atestado, problema de acesso), o professor precisava adiar o prazo de todos, o que também adiava o começo das correções.

## Decisão

1. **Dados:** tabela `atividades_prazo_individual` (atividade, aluno, prazo), uma linha por aluno e atividade. O prazo que vale para o aluno é o maior entre o dele e o da atividade, então adiar o prazo da turma nunca encurta o de ninguém.
2. **Quem concede:** o professor atual da turma do aluno, entre as turmas da atividade, como na correção (ADR 0018, regra 4). O aluno precisa estar aprovado numa turma não arquivada.
3. **Regras:** o novo prazo é depois de agora e depois do prazo da atividade. Pode ser dado antes ou depois de o prazo geral terminar. Não muda depois que a correção da redação do aluno começa, porque o texto já está congelado (RS02).
4. **Cancelar:** o professor pode cancelar a extensão; o aluno volta ao prazo da atividade, e o que já enviou fica.
5. **O que segue o prazo do aluno:** envio e edição, rascunho (ADR 0050) e o expurgo dele, listas e telas do aluno, e o começo da correção da redação dele (RN10). A reescrita continua sem prazo (ADR 0051). Os painéis de notas e a ordem das listas continuam pelo prazo da atividade.
6. **Avisos (ADR 0047):** o aluno é avisado quando o prazo é estendido ou cancelado, se a atividade já começou. O professor é avisado quando o prazo estendido termina, sem o nome do aluno. O aviso do fim do prazo geral não muda.
7. **Privacidade:** não há campo de motivo, para não guardar dado de saúde. Os prazos estendidos entram no pacote de dados do atendimento ao titular e somem com a conta ou a atividade.
8. **Auditoria:** conceder e cancelar ficam na trilha, com o id do aluno.

## Alternativas consideradas

- **Só o autor da atividade concede.** Se a turma mudar de professor, quem corrige não poderia estender.
- **Prazo em dias a mais.** A data e a hora são o que o aluno vê, e não mudam de sentido se o prazo geral mudar.
- **Reabrir a atividade para a turma toda.** É o que já existia, editando o prazo.

## Consequências

- O prazo deixa de ser uma coluna só: código novo que use o prazo para um aluno precisa perguntar `atividades.prazo_do_aluno`.
- Enquanto o prazo estendido não termina, a redação daquele aluno não pode ser corrigida, mesmo com as demais liberadas.

## Como medir (fitness functions)

- Testes de que só o aluno com extensão envia depois do prazo geral, e de que a correção dele espera o prazo dele.
- Teste de que professor de outra turma não muda o prazo.

## Revisões

- 2026-12-22: criado.
