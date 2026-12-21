# ADR 0047: Avisos no site (sininho)

- **Status:** Aceita (formato escolhido pelo Edwu em 21/12/2026; os eventos e prazos abaixo foram propostos por Claude e seguem para revisão dele)
- **Data:** 2026-12-21
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0006, 0007, 0011, 0018, 0026

## Contexto

O Escriba só enviava email em dois pontos (aprovação do professor e atendimento de denúncias). O Edwu pediu um sistema de notificações e escolheu o formato **só dentro do site**, sem email, para não depender de domínio próprio de email nem decidir ainda como tratar email de menores (ECA Digital).

## Decisão

1. **Onde fica:** o módulo `nucleo` guarda os avisos (tabela `nucleo_aviso`) e expõe `avisar(...)` pela interface pública. Os módulos de cima criam os avisos nos próprios serviços. Nenhum módulo importa o modelo de outro.
2. **Sem chave estrangeira**, como na auditoria (ADR 0018): o aviso guarda só o id do usuário e a exclusão da conta apaga os avisos por gancho.
3. **Tipos** (lista fechada com CHECK no banco, como na auditoria):
   - aluno: correção concluída, correção reaberta, entrada na turma aprovada, entrada recusada;
   - professor: redação nova (só no primeiro envio, sem o nome do aluno), pedido de entrada na turma, prazo da atividade encerrado;
   - administrador: professor aguardando aprovação.
4. **Sininho:** link "Avisos" no menu principal de quem está logado, com o número de não lidos escrito (não só cor) e dito ao leitor de tela. A tela lista os 100 avisos mais novos, com "Marcar como lido" e "Marcar todos como lidos" (POST com CSRF). Nada marca como lido só por abrir a lista.
5. **Endereço do aviso:** sempre um caminho do próprio site; `avisar` recusa qualquer outro.
6. **Sem repetição:** um aviso pode ter uma chave única por pessoa. O de prazo encerrado usa atividade e prazo, então rodar o comando de novo, ou mudar o prazo e encerrá-lo outra vez, não duplica nem esquece.
7. **Prazo encerrado:** o comando `avisar_prazos` cobre os prazos dos últimos 7 dias e deve rodar a cada hora, agendado no deploy.
8. **Retenção (LGPD, ADR 0006):** avisos lidos saem em 30 dias e os não lidos em 90, pelo comando `expurgar_avisos`, agendado uma vez por dia no deploy junto com os outros expurgos. Os avisos entram no pacote de dados do atendimento ao titular.
9. **Fora desta versão:** email, notificação do navegador (push), preferências por tipo e atualização do número sem recarregar a página.

## Alternativas consideradas

- **Sininho com email opcional.** Fica para depois: exige remetente de domínio próprio e decisão sobre email de menores.
- **Só email.** Sem histórico no site e com o risco de spam.
- **Chave estrangeira para o usuário.** Faria `nucleo` conhecer `contas`, contra a ordem das camadas do ADR 0011.

## Consequências

- O aluno e o professor passam a saber, sem procurar, quando algo mudou.
- Cada página de quem está logado faz uma contagem a mais no banco (índice por usuário).
- Dois comandos novos entram no agendamento do deploy (`avisar_prazos` e `expurgar_avisos`).
- O texto do aviso pode citar o nome da turma ou o tema da atividade; por isso a guarda é curta.
