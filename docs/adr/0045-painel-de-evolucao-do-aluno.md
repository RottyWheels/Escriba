# ADR 0045: Painel de evolução do aluno

- **Status:** Aceita (o Edwu pediu o painel em 21/12/2026 e aprovou o escopo em 25/12/2026)
- **Data:** 2026-12-21
- **Tipo:** Produto e implementação
- **Decisões relacionadas:** ADR 0005, 0017, 0018, 0044

## Contexto

O Edwu pediu um painel para o aluno acompanhar a própria evolução. O painel do professor (ADR 0044) já calcula as métricas por turma; falta a visão individual, do ponto de vista de quem escreve. Não há dado novo: as notas por competência e a nota final de cada correção concluída já existem.

## Decisão

1. **Tela.** `/minha-evolucao/`, no módulo `correcao` (`estatisticas.evolucao_do_aluno`, somente leitura, sem migração). Link "Evolução" no menu do aluno e um cartão no painel dele.
2. **Conteúdo.** Resumo (redações corrigidas, última nota, média, melhor e menor, variação da primeira à última); nota de cada redação em ordem de prazo, com a variação em relação à anterior; por competência, a média, a primeira e a última nota, a variação e a mais fraca; a competência mais fraca na última correção.
3. **Só correção concluída** e só do próprio aluno (`Correcao.objects.visiveis_para`, RN14). Rascunho e redação ainda em correção não aparecem.
4. **Sem comparação com a turma.** O aluno não vê média nem nota de colegas, para não expor dados de terceiros nem criar ranking. O Edwu aprovou em 25/12/2026: em turmas pequenas, a média também permitiria deduzir a nota de um colega.
5. **Acesso.** Só aluno (403 para os demais, login para anônimo). Aluno sem turma entra, e vê apenas o que já tem; sem correção, vê uma explicação.
6. **Apresentação.** Igual ao ADR 0044: tabelas com o número escrito e barra SVG de reforço, setas com texto (▲ Subiu, ▼ Caiu, ■ Estável), sem JavaScript nem `style` inline.

## Alternativas consideradas

- **Gráfico de linha.** Fica para depois, pelos mesmos motivos do ADR 0044 (texto em SVG no celular, leitor de tela).
- **Comparar com a média da turma.** Recusada nesta versão (item 4).
- **Metas e conquistas.** Fora do escopo pedido.

## Consequências

- O aluno vê o que melhorou e o que ainda pesa na nota, sem depender do professor.
- Faltam a conferência visual no celular e com o NVDA.

## Revisões

- 25/12/2026: a nota de cada redação ganhou um gráfico de linha acima da tabela (ADR 0070).
- 25/12/2026: a evolução do aluno ganhou novo desenho (ADR 0072).
