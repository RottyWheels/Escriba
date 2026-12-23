# ADR 0061: Uso abusivo do canal de denúncia

- **Status:** Aceita (o Edwu aprovou a proposta em 23/12/2026); as escolhas do item 7, feitas na implementação, foram aprovadas por ele em 23/12/2026
- **Data:** 2026-12-23
- **Tipo:** Produto, privacidade e segurança
- **Decisões relacionadas:** ADR 0017, 0018, 0020, 0026, 0047

## Contexto

O ECA Digital (Lei 15.211/2025, arts. 32 e 33) pede meios para identificar o abuso das denúncias, informação clara sobre o que é uso indevido e as sanções, sanções proporcionais, critérios objetivos, aviso, recurso, prazos e registro dos casos. O canal (ADR 0020) não tinha regra nenhuma. Este texto não é parecer jurídico, e a revisão jurídica segue pendente.

## Decisão

1. **É abuso:** relatar um fato que se sabe ser falso, para prejudicar alguém; usar o canal para ofender, ameaçar ou perseguir; enviar pela terceira vez uma denúncia já respondida, sem fato novo; fazer envios em massa ou automatizados; passar-se por outra pessoa. **Não é:** denúncia de boa-fé que não se confirma, crítica dura a uma correção, contestar uma resposta. Pedidos de acesso ou exclusão de dados nunca contam.
2. **Sanções:** advertência no primeiro abuso, conta suspensa por 7 dias no segundo em 12 meses e encerrada no terceiro. O abuso grave (ameaça, falsa acusação de crime) pula os degraus: suspensão de 30 dias ou encerramento. Com indício de crime, comunica-se também às autoridades.
3. **A suspensão é da conta inteira**, como a lei cita, e não só do envio de denúncias.
4. **Procedimento:** o administrador abre o caso sobre a denúncia, com critério e motivo; a pessoa é avisada por email e no sininho; tem 10 dias para recorrer pelo canal público, citando o protocolo; o recurso é respondido em até 15 dias. A sanção começa depois do prazo ou da negativa; no abuso grave, na hora.
5. **O mesmo administrador julga o recurso**, porque hoje só há um. É um limite declarado.
6. **Quem não tem conta** tem o caso registrado, sem bloqueio do email: um responsável bloqueado não conseguiria exercer os direitos do aluno. Os casos são guardados por 5 anos, como as denúncias.
7. **Escolhas da implementação:**
   1. O bloqueio fica numa tabela própria (`contas_bloqueio`), separada de `is_active`, e é conferido no login e a cada pedido. Assim a sanção começa na data certa sem tarefa agendada.
   2. O recurso é ligado ao caso sozinho quando o protocolo e o email (ou a conta) conferem dentro dos 10 dias. A tela responde igual quando não conferem. O administrador também pode decidir um caso sem recurso ligado, para o que chegar por outro meio.
   3. No abuso grave com encerramento, a conta é bloqueada na hora e sem data de fim; o recurso aceito a libera.
   4. O encerramento bloqueia o acesso e não apaga dados. A pessoa ainda pode pedir a exclusão pelo canal. As turmas de um professor encerrado não são arquivadas automaticamente.
   5. De quem não tem conta, o caso registra só a advertência, enviada por email.
   6. Os casos saem no mesmo comando que apaga as denúncias (`excluir_denuncias_vencidas`), 5 anos depois da decisão do recurso ou do fim do prazo.
   7. A comunicação às autoridades é feita pelo administrador fora do sistema; o caso só guarda a marca de indício de crime.

## Alternativas consideradas

Bloquear só o envio de denúncias (prejudica menos os estudos, mas se afasta da lei); suspender sem advertência; fazer a sanção valer na hora em todos os casos; indicar um segundo revisor; bloquear o email de quem não tem conta; guardar o caso por 1 ano.

## Consequências

- Há um assunto novo no canal, "Recurso contra uma sanção", e telas do administrador em `/administracao/abuso/`.
- A análise é manual, apoiada pelo limite de 5 envios por hora por IP.
- Uma mensagem abusiva enviada com o assunto de pedido de dados não pode virar caso.
- Quem excluir a conta e se cadastrar de novo começa a contagem do zero.
- O professor continua sem ver denúncias nem casos.
