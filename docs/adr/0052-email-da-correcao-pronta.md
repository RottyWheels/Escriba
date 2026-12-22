# ADR 0052: Email ao aluno quando a correção fica pronta

- **Status:** Aceita (o Edwu pediu o email em 22/12/2026 e delegou as escolhas abaixo, feitas por Claude)
- **Data:** 2026-12-22
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0006, 0020, 0047

## Contexto

O aluno só sabia que a correção tinha saído se entrasse no site e visse o sininho (ADR 0047). O ADR 0047 deixou o email de fora, entre outros motivos porque faltava decidir como tratar email de adolescentes (ADR 0020). Os modelos de email em HTML já existem.

## Decisão

1. **Quando:** ao concluir a correção, depois de a transação gravar. O aviso no site continua igual.
2. **Uma vez por redação:** reabrir e concluir de novo não manda outro email. A data do envio fica na correção (`email_enviado_em`). Se o envio falhar, a conclusão vale, o log registra só o id e a próxima conclusão daquela redação tenta de novo. Não há reenvio automático.
3. **Conteúdo mínimo:** o nome do aluno, a frase de que a correção está pronta e o link do resultado, que pede login. Sem nota, comentário, trecho da redação, tema, turma nem nome do professor, porque a caixa de email pode ser lida por outras pessoas.
4. **Sem isca de engajamento:** é um aviso de serviço, sem lembretes, contagens ou pedidos para voltar (ADR 0020).
5. **Sem opção de desligar** nesta versão: é no máximo um email por redação enviada.
6. **Só o aluno e só este evento.** Os demais avisos seguem apenas no site. Este ADR substitui, somente para a correção concluída, o "sem email" do ADR 0047.

## Alternativas consideradas

- **Um email a cada conclusão.** Um professor que reabre várias vezes para ajustes encheria a caixa do aluno.
- **Nota no corpo do email.** Mais cômodo, mas leva o resultado de um adolescente para fora do sistema.
- **Fila com reenvio.** Exigiria um serviço a mais no servidor (ADR 0010).

## Consequências

- O envio acontece na própria requisição do professor, como os outros emails do sistema; um servidor de email lento atrasa a resposta.
- No deploy, o remetente e o `SITE_URL` precisam estar configurados.
- Uma migração nova em `correcao`.
