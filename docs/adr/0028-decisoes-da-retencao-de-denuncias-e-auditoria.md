# ADR 0028: Decisões de implementação dos prazos de guarda e de resposta

- **Status:** Aceita
- **Data:** 2026-12-13
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0007, 0018, 0020, 0026

## Contexto

A revisão de 2026-12-13 do ADR 0026 fixou os prazos do canal de denúncia: resposta em até 15 dias (LGPD, art. 19), denúncias guardadas por 5 anos depois de respondidas e trilha de auditoria por no mínimo 6 meses (Marco Civil da Internet, art. 15). Ficaram como pendência de implementação a exclusão das denúncias vencidas, a limpeza da auditoria e o destaque na fila das denúncias perto do prazo. Na implementação, 10 escolhas foram feitas no código sem estarem escritas em nenhum ADR. Elas foram listadas para revisão, e o Edwu aprovou todas como estão implementadas em 2026-12-13.

## Decisão

As decisões abaixo valem como estão no código (decisão do Edwu, 2026-12-13).

**Auditoria**

1. **Expurgo sem abrir a trilha:** a migração `nucleo/0008` troca a função do gatilho da trilha (ADR 0018). UPDATE continua sempre recusado. DELETE só passa com as duas condições juntas: a marca `escriba.expurgo_auditoria` ligada na transação (`SET LOCAL`, feita por `nucleo.servicos.expurgar_auditoria`) e o evento com mais de 183 dias. Um `.delete()` por engano ou um SQL solto continuam barrados, e nem o expurgo apaga um evento recente: o piso de 183 dias está no banco, não só no código. Não foi escolhida uma função `SECURITY DEFINER` com um papel separado no PostgreSQL, que exigiria dois usuários e mudaria o deploy, nem desligar o gatilho durante o expurgo.
2. **Registros de acesso:** login, falha de login e falha de MFA ficam 1 ano, o dobro do mínimo do Marco Civil, para cobrir um pedido que chegue perto do fim dos 6 meses.
3. **Demais eventos da auditoria:** ficam 5 anos, como as denúncias, porque comprovam o que aconteceu com notas, redações, turmas e denúncias.
4. **O expurgo fica na trilha:** dois tipos de evento novos, `auditoria_expurgada` e `denuncias_excluidas`, só com a quantidade, sem ids. Rodar sem nada a apagar não registra nada.

**Denúncias**

5. **Marco da guarda:** os 5 anos contam de `respondida_em`. Denúncia aberta ou em análise nunca vence. A conta usa o mesmo dia do calendário (29 de fevereiro vira 28), não 1.825 dias corridos.
6. **Destaque na fila:** "Vence em N dias" a partir de 5 dias do fim (10º dia) e "Vencido há N dias" depois, em texto e com ícone, não só por cor (WCAG 1.4.1). O prazo conta 15 dias corridos a partir do envio, e "em análise" não o suspende.
7. **Ordem da fila:** primeiro as que esperam resposta, da mais antiga para a mais nova; depois as respondidas, da mais recente para a mais antiga. Não há ordenação escolhida pelo administrador.
8. **Prazo visível para quem enviou:** a página da denúncia mostra o prazo de resposta enquanto ela não é respondida.

**Comandos**

9. **Um comando por módulo:** `excluir_denuncias_vencidas` (módulo `denuncias`) e `expurgar_auditoria` (módulo `nucleo`), em vez de um comando único, para respeitar as camadas do import-linter. Os dois têm `--dry-run` e podem rodar de novo sem efeito.
10. **Agendamento:** os comandos rodam uma vez por dia, agendados no deploy. Nenhuma infraestrutura de agendamento foi criada agora.

## Consequências

**Positivas**

- As três pendências de implementação do ADR 0026 estão resolvidas.
- A trilha continua imutável para tudo o que não é o expurgo, e o banco garante o piso de 6 meses.

**Negativas**

- Quem é dono das tabelas no PostgreSQL ainda pode apagar ou alterar a trilha de qualquer jeito, como antes; só um papel separado resolveria.
- Enquanto o deploy não agendar os comandos, a exclusão não acontece sozinha.

## Referências

- Lista de decisões da retenção, aprovada pelo Edwu em 2026-12-13 (conversa do projeto).
- Lei 13.709/2018 (LGPD), arts. 15, 16 e 19; Lei 12.965/2014 (Marco Civil da Internet), art. 15.
