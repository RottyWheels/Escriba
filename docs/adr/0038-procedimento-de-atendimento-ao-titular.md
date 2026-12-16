# ADR 0038: Procedimento de atendimento ao titular de dados

- **Status:** Proposta (aguarda a revisão do Edwu)
- **Data:** 2026-12-16
- **Tipo:** Privacidade e processo
- **Decisões relacionadas:** ADR 0006, 0020, 0026, 0028, 0030, 0031, 0037

## Contexto

O sistema já exporta e exclui dados a pedido (RF36, ADR 0031), e o ADR 0037 decidiu que o pedido do próprio usuário é confirmado pelo email da conta e o do responsável, com o professor da turma. Faltava o procedimento escrito: como receber, confirmar a identidade, guardar a evidência e a justificativa, tratar o responsável legal, e cumprir o prazo (risco R10 da avaliação de riscos). O procedimento completo está em `docs/procedimento-atendimento-titular.md`. As decisões abaixo são propostas; cada uma pode ser trocada na revisão do Edwu.

## Decisão

1. **Um só canal, com protocolo.** Todo pedido vira uma denúncia no canal de contato. Pedido por email recebe orientação em até 3 dias para usar o canal; o prazo de 15 dias conta do email.
2. **Titular com conta.** Pedido de acesso ou correção feito logado vale como identidade confirmada. Pedido de exclusão, ou feito sem login, só segue depois de resposta enviada pelo email da conta.
3. **Responsável.** O atendente pergunta ao professor da turma, no email da conta dele, se conhece aquela pessoa como responsável pelo aluno. A mensagem não diz o que foi pedido. Sem "sim" do professor, o pedido é recusado como "vínculo não confirmado".
4. **Aviso ao aluno.** Quando o responsável pede acesso ou exclusão, o aluno com conta é avisado no email da conta, salvo risco apontado pelo professor.
5. **Dado entregue só a endereço confirmado.** O ZIP vai cifrado, com a senha em mensagem separada (para o responsável, pelo professor, em pessoa).
6. **Ficha do atendimento** com protocolo, tipo, método de confirmação, quem confirmou, decisão e motivo. Por enquanto fica na resposta da denúncia, sem dado pessoal além de ids. As respostas de confirmação ficam no email do atendente, pelo prazo da denúncia.
7. **Recusa sempre respondida**, com motivo escolhido numa lista curta e com a menção à ANPD.
8. **Prazo e escalonamento.** Confirmação pedida em até 3 dias; lembrete no dia 5; o dia 10 destaca na fila; no dia 15 há resposta mesmo sem confirmação ("não confirmado"). O prazo não é suspenso. Se o atendente ficar mais de 5 dias fora, designa outro administrador.
9. **Sinais de fraude** (email diferente do da conta, professor nega o vínculo, pressa ou ameaça) param o atendimento e avisam o email da conta.
10. **Mudanças no sistema só listadas**, não implementadas: ficha interna na denúncia, abrir pedido em nome da pessoa, confirmação por código, tela de confirmação do professor, aviso diário de prazo, link temporário para o ZIP e segundo administrador.

## Consequências

**Positivas**
- O risco R10 passa a ter procedimento escrito, com evidência e justificativa por pedido.
- O responsável não recebe dados de um adolescente só pela palavra dele.

**Negativas**
- O atendimento é manual e depende de uma pessoa (o Edwu), com risco para o prazo de 15 dias nas ausências.
- A ficha na resposta da denúncia é visível a quem enviou, até a mudança no sistema.
- O professor ganha mais uma tarefa, a de confirmar vínculos.
- Avisar o aluno pode expor um pedido legítimo do responsável a um adolescente em conflito com ele; por isso o professor pode apontar risco.

## Como medir

- Cada pedido atendido tem a ficha preenchida e, no caso de exclusão ou exportação, o evento na auditoria.
- A fila não tem pedido de dados vencido.
- Na revisão jurídica: conferir o prazo, o meio de confirmação, o aviso ao aluno e a entrega do ZIP.

## Referências

- `docs/procedimento-atendimento-titular.md`, `docs/avaliacao-de-riscos.md` (R7, R10).
- Lei 13.709/2018 (LGPD), arts. 18 e 19; Lei 15.211/2025 (ECA Digital).
