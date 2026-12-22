# ADR 0057: Resumo diário das redações novas ao professor

- **Status:** Aceita (o Edwu pediu o email em 22/12/2026 e delegou as escolhas abaixo, feitas por Claude)
- **Data:** 2026-12-22
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0006, 0010, 0047, 0051, 0052

## Contexto

O professor só sabia das redações novas pelo sininho (ADR 0047). Um email a cada envio encheria a caixa: uma turma inteira pode enviar no mesmo dia.

## Decisão

1. **Quando:** o comando `enviar_resumo_diario` roda uma vez por dia, agendado no servidor, de manhã.
2. **O que entra:** as redações que aguardam correção, chegaram nos últimos 7 dias e ainda não apareceram num resumo, reescritas incluídas. A que já começou a ser corrigida não entra.
3. **Uma vez cada:** a redação guarda quando entrou no resumo (`resumo_em`). O aluno editar o envio não a traz de volta. Se o envio de um email falhar, o log registra só o id do professor e as redações voltam na próxima execução.
4. **Sem novidade, sem email.** Não há email vazio nem lembrete do que está parado (ADR 0047).
5. **Conteúdo mínimo:** o total e, por atividade e turma, quantas redações e reescritas, com o tema, o prazo e o link para "Redações recebidas", que pede login. Sem nome de aluno, texto ou nota, porque a caixa de email pode ser lida por outras pessoas.
6. **Destinatário:** o professor atual da turma, ativo e aprovado.
7. **Sem opção de desligar** nesta versão: é no máximo um email por dia, e só com novidade.
8. O sininho continua igual, e o aluno segue recebendo só o email da correção pronta (ADR 0052).

## Alternativas consideradas

- **Um email a cada envio.** Dezenas de emails no dia do prazo.
- **Guardar a hora do último resumo de cada professor.** Um envio gravado durante a execução poderia ficar de fora; a marca na redação não tem essa janela.
- **Só as redações de atividades com prazo encerrado.** O professor saberia mais tarde. O email já diz quando a correção abre.
- **Fila ou agendador dentro da aplicação.** Exigiria um serviço a mais no servidor (ADR 0010).

## Consequências

- Uma migração nova em `redacoes`.
- Rodar o comando duas vezes no mesmo dia pode gerar um segundo email, só com o que chegou no intervalo.
- No deploy, o comando precisa ser agendado, com o remetente e o `SITE_URL` configurados.
- Na primeira execução entram as redações dos 7 dias anteriores.
