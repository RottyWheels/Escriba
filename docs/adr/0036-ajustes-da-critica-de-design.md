# ADR 0036: Ajustes da crítica de design

- **Status:** Aceita (aprovada pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0005, 0016, 0024, 0029, 0032, 0033

## Contexto

Uma crítica de design das telas levantou problemas na correção, no celular e na tela da turma. Os ajustes foram listados ao Edwu, e as duas decisões novas (notas em botões e a cor de perigo) foram mostradas em imagem e aprovadas antes da implementação.

## Decisão

**Notas em botões de opção.** Cada competência é um `fieldset` com seis rádios, de 0 a 200, e o nome do nível embaixo da nota: Ausente, Precário, Insuficiente, Mediano, Bom e Excelente. "Sem nota" continua disponível, abaixo dos botões, para o rascunho. São seis colunas a partir de 768 px e três abaixo disso. Substitui o `<select>` por competência.

**Nota final presa embaixo.** O total, quantas notas faltam e os botões "Salvar rascunho" e "Concluir correção" ficam num rodapé `sticky`, fora do formulário e ligados a ele pelo atributo `form`. A página reserva `scroll-padding-bottom` para o foco não ficar atrás do rodapé.

**Metadados compactos.** Aluno, turma, tema e status da redação ficam lado a lado, numa faixa.

**Cor de perigo própria.** `--color-erro` passa de `#862a13`, que era o mesmo valor da `rubrica-forte`, para o vinho `#8e1f4f` (7,4:1 sobre o papiro), com fundo `#f5dce6`. Vale para ações destrutivas e mensagens de erro. O vermelho fica para a marca.

**No celular.** O `h1` usa `clamp()`, de 28 a 40 px, e nos cartões de lista o nome da coluna fica ao lado do valor. Este ponto ajusta os cartões do ADR 0033.

**Na turma.** "Excluir turma" vai para o fim da página, separado de Editar e Arquivar, e continua passando pela tela de confirmação que já existia. A matrícula só aparece quando foi informada. O código de entrada ganha um botão "Copiar", que só aparece com JavaScript e anuncia o resultado numa região `status`.

**Siglas dos marcadores** passam de 12 para 13 px.

**Texto secundário não muda.** `tinta-suave` foi medido nas telas renderizadas: 7,43:1 sobre a folha, 6,75:1 sobre o papiro e 5,89:1 sobre o papiro escuro, todos acima de 4,5:1.

## Consequências

**Positivas**
- Dar uma nota é um clique, com a escala inteira à vista, e concluir não exige rolar até o fim.
- Um botão de excluir ou uma mensagem de erro não se confunde mais com o botão principal.

**Negativas**
- A seção de notas fica mais alta do que com os cinco `select`.
- No celular o rodapé ocupa cerca de um quinto da tela.
- O botão "Copiar" depende da API de área de transferência, que exige HTTPS fora de `localhost`.

## Como medir

- `e2e/test_correcao.py`: as notas pelos rádios, o total e a conclusão pelo rodapé, com o axe.
- `e2e/test_responsividade.py`: o botão "Copiar" e o aviso.
- `tests/test_telas_correcao.py` e `tests/test_telas_contas.py`: as opções de nota, a matrícula omitida e a posição do "Excluir turma".
