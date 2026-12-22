# ADR 0051: Reescrita da redação corrigida

- **Status:** Aceita (o Edwu pediu a melhoria em 22/12/2026 e delegou as escolhas abaixo, feitas por Claude)
- **Data:** 2026-12-22
- **Tipo:** Dados e produto
- **Decisões relacionadas:** ADR 0018, 0023, 0044, 0045, 0049, 0050, 0052

## Contexto

Havia uma redação por aluno e atividade, congelada quando a correção começava. O aluno lia os marcadores e as notas, mas não tinha como aplicar o que aprendeu e ver a diferença. A correção só começa depois do prazo, então a reescrita acontece sempre depois dele.

## Decisão

1. **Versões.** Cada reescrita é uma linha nova em `redacoes_redacao`, com a coluna `versao` (a unicidade passa a ser aluno, atividade e versão). Tem a própria correção, com marcadores, comentários e notas. A versão anterior e a correção dela não mudam.
2. **Quando pode.** Depois de a correção da última versão ser concluída, pelo autor, aprovado na turma da redação e com a turma não arquivada. A versão nova fica na mesma turma.
3. **Sem prazo e sem limite de versões.** O prazo da atividade já passou. O que limita é que cada versão nova só começa depois de a anterior ser corrigida.
4. **Envio.** Texto ou PDF, como no primeiro envio. Texto idêntico ao da versão anterior é recusado. Enquanto a correção não começa, o aluno pode trocar a reescrita enviada.
5. **Professor.** Recebe o aviso "Reescrita nova", vê a versão na lista de redações e corrige na mesma tela. Corrigir é opcional. Pode reabrir a correção de uma versão anterior a qualquer momento.
6. **Comparação.** Uma tela mostra uma reescrita ao lado da versão anterior: notas por competência com a variação, o que mudou no texto (riscado e sublinhado, com aviso para leitor de tela) e os dois textos com marcadores e comentários. Entre PDF e texto, ou entre PDFs, não há destaque de diferenças, só os arquivos. Cada correção só aparece para quem já a veria: o aluno, só concluída.
7. **Notas e painéis.** Só a primeira versão entra nas médias, na evolução e nas contagens de andamento. Ela é a nota da atividade, feita no prazo e nas mesmas condições para todos.
8. **Email e avisos.** Como cada versão é uma redação, vale o ADR 0052: um email por versão, quando a correção dela fica pronta.
9. **Rascunho.** O ADR 0050 vale para a reescrita, sem prazo. Ao começar uma correção, o rascunho daquele aluno na atividade é apagado, porque já não pode ser enviado. O expurgo passa a exigir também 30 dias sem salvar, para não apagar o rascunho de uma reescrita recente.
10. **Dados pessoais.** As versões entram no pacote do atendimento ao titular e saem na exclusão da conta.

## Alternativas consideradas

- **Trocar o texto da mesma redação.** Perderia o texto corrigido e deixaria os marcadores apontando para posições erradas.
- **Tabela separada de histórico.** A reescrita não poderia ser corrigida pelas telas que já existem.
- **A reescrita substituir a nota.** Mudaria notas já dadas e compararia alunos que reescreveram com os que não reescreveram.
- **Prazo definido pelo professor.** Mais um campo e uma regra por atividade; pode ser pedido depois.

## Consequências

- O professor pode receber mais redações. Ele decide quais reescritas corrigir.
- Voltar a migração só funciona se não houver reescrita gravada.
- Faltam a conferência visual e com o NVDA da tela de comparação.
