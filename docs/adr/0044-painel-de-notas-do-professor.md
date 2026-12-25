# ADR 0044: Painel de notas do professor

- **Status:** Aceita (escopo aprovado pelo Edwu em 20/12/2026)
- **Data:** 2026-12-20
- **Tipo:** Produto e implementação
- **Decisões relacionadas:** ADR 0005, 0013, 0017, 0018, 0024, 0029

## Contexto

O Edwu pediu telas para o professor acompanhar as notas da turma e de todas as turmas que leciona. Até aqui o professor só via a nota de cada redação, uma por vez. Os dados já existem: cada correção concluída tem as cinco notas por competência (0 a 200) e a nota final calculada pelo banco (ADR 0018 e 0024). A tela precisa respeitar a CSP estrita, o WCAG 2.1 AA e o RNF12 (nada identificado só pela cor).

## Decisão

1. **Telas.** `/painel/notas/` mostra todas as turmas do professor; `/turmas/<id>/notas/` mostra uma turma. Há links no menu principal ("Notas"), no painel do professor e na página da turma. O código fica no módulo `correcao` (`estatisticas.py`, somente leitura), sem mudar o modelo nem criar migração. `contas.servicos.turmas_do_professor` devolve as turmas do professor com as arquivadas, para o painel listar também as turmas que ainda não têm correção.
2. **Métricas.** Média, mediana, maior e menor nota final; média de cada competência, com a mais fraca destacada em texto; distribuição da nota final em cinco faixas de 200 pontos (0–200, 201–400, 401–600, 601–800, 801–1000); média por atividade em ordem de prazo (a evolução); andamento (aguardando e em correção) por turma e por atividade; na turma, a tabela de alunos com a nota em cada atividade, a média e a tendência (subiu, caiu ou estável, pela última nota contra a anterior). A comparação entre turmas aparece quando há mais de uma no recorte.
3. **Só correção concluída entra nas notas.** Rascunho e redação em correção aparecem apenas nas contagens de andamento, que não dependem do período.
4. **Filtros.** Atividade, período (pela data de conclusão, com o dia final incluído) e, na visão geral, as turmas e a opção de incluir arquivadas (por padrão ficam de fora). Vão por GET, então a URL guarda o recorte. Filtro inválido mostra o erro e nenhum número, para não exibir dados de um recorte que o professor não pediu.
5. **Autorização e privacidade.** Só o professor aprovado, e só das turmas dele, pelo mesmo escopo das redações (`visiveis_para`); turma de outro professor dá 404, aluno e administrador dão 403. O painel não guarda dados novos e não grava evento de auditoria ao ser aberto; os nomes dos alunos aparecem só na tela da turma, que o professor da turma já pode ver.
6. **Gráficos.** Cada gráfico é uma tabela com legenda, o número escrito em cada linha e uma barra em SVG como reforço, escondida do leitor de tela. O tamanho da barra é atributo SVG, sem `style` inline nem biblioteca de gráficos, compatível com a CSP. A barra tem borda e trilho, então não depende só da cor. No celular a tabela rola na horizontal.
7. **Sem exportação** nesta versão.

## Alternativas consideradas

- **Biblioteca de gráficos (Chart.js e semelhantes).** Exige JavaScript, a CSP precisaria de ajustes e o gráfico em canvas não é legível por leitor de tela. Recusada.
- **Gráfico de linha para a evolução.** Ficou como tabela com barras: dá a mesma leitura, com os valores escritos, e evita texto dentro de SVG que encolhe no celular. Pode voltar numa versão futura.
- **HTMX para trocar só o miolo ao filtrar.** O HTMX ainda não está no repositório (ADR 0013). O formulário GET funciona sem JavaScript e a página é leve; HTMX entra quando houver uma tela que precise.
- **Auditar cada abertura do painel.** Os dados já são do professor e não saem do sistema; a trilha ficaria cheia de eventos sem valor para contestação (ADR 0007). Pode ser reaberto se o Edwu quiser.

## Consequências

- O professor vê o andamento sem abrir redação por redação, e vê qual competência a turma mais erra.
- As contas são feitas em Python sobre as linhas já filtradas: é simples de testar e basta para o tamanho de uma turma. Com milhares de correções por professor seria preciso agregar no banco.
- Aluno excluído some das médias junto com a correção (ADR 0018, LGPD).
- Faltam a conferência visual no celular e com o NVDA (ADR 0016).

## Revisões

- 22/12/2026: o item 7 (sem exportação) foi substituído pelo ADR 0056.
- 25/12/2026: a evolução por atividade ganhou um gráfico de linha acima da tabela (ADR 0070).
- 25/12/2026: o painel ganhou novo desenho (ADR 0072).
