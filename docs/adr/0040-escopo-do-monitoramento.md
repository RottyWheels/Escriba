# ADR 0040: Escopo do monitoramento no primeiro deploy

- **Status:** Aceita (aprovada pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Infraestrutura
- **Decisões relacionadas:** ADR 0009, 0015, 0019, 0028, 0037

## Contexto

A revisão externa do deploy pediu métricas, alertas, logs centralizados, monitoramento dos expurgos agendados, alerta de disco e atenção à fila de denúncias. O ADR 0019 só previa os alarmes do Lightsail e o alerta do Budgets. O servidor é uma instância de 2 GB com poucos usuários no começo, o plano gratuito da AWS é limitado e o orçamento é o de um projeto pessoal. O repositório já tem `/healthz`, logs no console e os comandos `expurgar_auditoria`, `excluir_denuncias_vencidas` e `clearsessions`.

Foram comparados três níveis:

| Nível | O que traz | Custo | Esforço |
|---|---|---|---|
| Mínimo viável | Alarmes do Lightsail, monitor externo, ping por rotina, alerta de disco, aviso de denúncia perto do prazo, logs com rotação no servidor | Zero | 1 a 2 dias |
| Intermediário | Mínimo, mais rastreio de erros (Sentry gratuito) e logs no CloudWatch com retenção de 6 meses | Cerca de US$ 1 a 3 por mês (estimativa) | 3 a 4 dias |
| Completo | Intermediário, mais métricas, painéis e alertas por limiar | Cerca de US$ 5 a 12 por mês (estimativa) | 5 a 7 dias |

## Decisão

Adotar o **mínimo viável** no primeiro deploy:

1. **Disponibilidade.** Alarmes do Lightsail (CPU e falha na verificação de status) e um monitor externo gratuito em `/healthz`.
2. **Rotinas agendadas.** `expurgar_auditoria`, `excluir_denuncias_vencidas`, `clearsessions` e o backup avisam um serviço de ping (tipo Healthchecks.io) ao terminar com sucesso. A ausência do aviso gera alerta por email.
3. **Disco.** Um script agendado confere o uso do volume e dispara o alerta acima de um limite (começando em 80%), porque o Lightsail não mede disco sozinho.
4. **Fila de denúncias.** Um comando diário avisa o administrador por email das denúncias a poucos dias do prazo de 15 dias (ADR 0028). Ele entra na mesma rotina agendada e no mesmo ping.
5. **Logs.** Ficam nos contêineres, com rotação por tamanho e o prazo de 6 meses para logs com IP (ADR 0037), sem coleta centralizada.
6. **Fase 2.** Rastreio de erros, CloudWatch Logs, métricas e painéis ficam para depois do primeiro deploy, como exercício de AWS, e voltam a ser decididos em novo ADR.

## Consequências

**Positivas**
- Custo zero e pouco código, sem carga extra nos 2 GB da instância.
- Cobre os itens da revisão externa, em especial a falha silenciosa dos expurgos e do backup.

**Negativas**
- Sem métricas nem painéis: diagnosticar lentidão depende de entrar no servidor.
- Erros da aplicação só aparecem lendo os logs do contêiner. Não há agregação nem busca.
- Os serviços de ping e de monitor são contas externas a mais, com planos gratuitos que podem mudar.

## Como medir

- Parar de propósito uma rotina e o site, e conferir que o alerta chega por email.
- Encher o disco de teste acima do limite e conferir o alerta.
- Criar uma denúncia de teste com prazo vencendo e conferir o aviso.

## Revisões

Nada ainda. Este ADR complementa o item de monitoramento do ADR 0019.
