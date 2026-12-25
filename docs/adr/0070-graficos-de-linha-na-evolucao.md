# ADR 0070: Gráficos de linha na evolução

- **Status:** Aceita (o Edwu aprovou em 25/12/2026)
- **Data:** 2026-12-25
- **Tipo:** Produto e implementação
- **Decisões relacionadas:** ADR 0005, 0017, 0044, 0045, 0062

## Contexto

Os ADRs 0044 e 0045 mostram a evolução da turma e do aluno como tabela com barras, e
deixaram o gráfico de linha para depois: texto dentro de SVG encolhe no celular, o leitor
de tela não lê o desenho e uma biblioteca de gráficos pediria mudança na CSP. O Edwu pediu
a linha.

## Decisão

1. **Onde.** Na "Nota de cada redação" do aluno e na "Evolução por atividade" do professor
   (turma e todas as turmas). Distribuição de notas, competências e comparação entre turmas
   continuam em barras, porque não são uma sequência no tempo.
2. **Como.** SVG montado no servidor, sem biblioteca, sem JavaScript e sem `style` inline.
   A escala é fixa, de 0 a 1000. Os pontos são igualmente espaçados, na ordem dos prazos.
3. **Rótulos fora do desenho.** A escala e a primeira e a última data e nota são texto em
   HTML, que não encolhe. Cada ponto tem uma dica com data e nota para o mouse.
4. **Acessibilidade.** O gráfico é escondido do leitor de tela e a tabela continua logo
   abaixo, com todos os valores.
5. **Com menos de dois pontos** não há gráfico.

## Alternativas consideradas

- **Biblioteca de gráficos.** Recusada pelos motivos do ADR 0044.
- **Eixo proporcional às datas.** Atividades próximas se amontoariam.

## Consequências

- Revê a alternativa "gráfico de linha" recusada nos ADRs 0044 e 0045.
- No toque não há dica; os valores estão na tabela.
- Falta a conferência com o NVDA.

## Revisões

- 25/12/2026: o gráfico passou a ter pontos selecionáveis e linha da média (ADR 0072).
