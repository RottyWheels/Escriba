# ADR 0049: Aluno em várias turmas

- **Status:** Aceita (o Edwu delegou estas escolhas em 22/12/2026)
- **Data:** 2026-12-22
- **Tipo:** Dados e regras de acesso
- **Decisões relacionadas:** ADR 0017, 0018, 0020, 0047, 0048

## Contexto

O ADR 0018 dava ao aluno uma turma só (`contas_usuario.turma_id`), e a regra 7 dele só deixava trocar quando a turma fosse arquivada ou pelo administrador. Na escola, o mesmo aluno pode ter redação com mais de um professor, ou estar na turma regular e numa turma de reforço. O Edwu pediu que o aluno possa participar de mais de uma turma.

## Decisão

**Dados**

- Tabela `contas_vinculo_turma` (aluno, turma, `aprovada_em`, `criado_em`), única por aluno e turma. `aprovada_em` nulo é pedido pendente. Substitui `turma_id` e `turma_aprovada_em` de `contas_usuario`.
- Três migrações (`contas` 0003 a 0005): criam a tabela, copiam a turma de cada aluno, aprovada ou pendente, e apagam as colunas antigas. A volta grava uma turma por aluno (a aprovada há mais tempo); as demais se perdem.

**Entrada e saída**

- O aluno pede entrada em quantas turmas precisar, cada uma pelo código, sem sair das outras e sem limite de quantidade. O limite de tentativas do código (ADR 0030) continua.
- Cada entrada continua dependendo da aprovação do professor daquela turma (ADR 0020). A recusa apaga só aquele pedido.
- O aluno não sai sozinho de uma turma, como antes. Saem com ele o professor da turma (remover) e o administrador.
- Turma arquivada não recebe pedidos; quem já estava aprovado continua nela.
- O administrador deixa de "trocar" a turma: na tela "Turmas do aluno" ele inclui o aluno em outra (a entrada fica pendente e o professor é avisado) ou o retira de uma. A auditoria usa `aluno_turma_solicitada` e `aluno_turma_removida`, com o administrador como ator. O tipo `aluno_turma_alterada` fica só para o histórico.

**Acesso**

- O aluno vê as atividades e os textos motivadores de todas as turmas em que está aprovado. Com mais de uma, cada atividade diz de qual turma é. Do pedido pendente, o painel mostra só a contagem.
- O professor vê o aluno pelas turmas dele, e não fica sabendo das outras turmas do aluno. O administrador vê todas.

**Redação**

- Continua uma redação por aluno e atividade. Quando a mesma atividade vale para duas turmas em que o aluno está, a redação grava uma delas no primeiro envio: uma não arquivada antes de uma arquivada e, entre elas, a que o aprovou primeiro. As duas turmas são do mesmo autor da atividade.
- A turma gravada segue imutável, e o acesso do professor continua por ela (regra 4 do ADR 0018).

## Consequências

**Positivas**

- O aluno não precisa mais perder uma turma para entrar em outra.
- Cada professor continua decidindo quem entra na própria turma.

**Negativas**

- No painel de notas, um aluno nas duas turmas de uma mesma atividade aparece só na turma gravada na redação.
- Um aluno pode pedir entrada em várias turmas e gerar vários pedidos; a contenção é o código, que só o professor distribui, e a aprovação.
- "Só aluno tem vínculo com turma" deixa de ser um CHECK no banco, porque agora olha outra linha; fica no serviço, com teste.

## Como medir (fitness functions)

- Testes de que a aprovação, a recusa e a remoção valem só para a turma em questão.
- Teste de que o professor não vê o nome das outras turmas do aluno.
- Teste de que a mesma atividade em duas turmas gera uma redação só.

## Revisões

- 2026-12-22: criado, substituindo a turma única e a regra 7 do ADR 0018.
