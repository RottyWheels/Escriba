# ADR 0065: Descrição do nível na própria nota, sem o botão "Sem nota"

- **Status:** Aceita (o Edwu pediu em 23/12/2026 e aprovou as escolhas da implementação em 25/12/2026)
- **Data:** 2026-12-23
- **Tipo:** Produto e acessibilidade
- **Decisões relacionadas:** ADR 0005, 0035, 0054

## Contexto

Na correção, cada competência tinha um botão "Sem nota" abaixo dos seis níveis e uma lista "O que cada nível significa" que abria e fechava. O Edwu pediu para tirar o "Sem nota", por entender que é o mesmo que zero, para começar em 200 se o ENEM partisse de 200 e descontasse, e para mostrar a explicação em uma dica na própria nota.

A [cartilha do Enem 2026](https://download.inep.gov.br/publicacoes/institucionais/avaliacoes_e_exames_da_educacao_basica/cartilha_enem_2026.pdf) diz que "cada avaliador(a) atribuirá uma nota entre 0 (zero) e 200 (duzentos) pontos para cada uma das cinco competências". Não há nota inicial nem desconto. No sistema, "Sem nota" era "ainda não avaliei", diferente de zero.

## Decisão

1. O botão "Sem nota" sai. Nenhuma nota vem marcada, e competência sem botão marcado continua sem nota: o rascunho aceita, e concluir exige as cinco.
2. A descrição do nível aparece em uma dica ao passar o mouse, clicar, tocar ou focar a nota pelo teclado. Esc ou um toque fora a fecham (WCAG 1.4.13).
3. O leitor de tela recebe a descrição pelo `aria-describedby` de cada botão.
4. Sem JavaScript, a lista que abre e fecha continua (`noscript`).

## Alternativas consideradas

- **Marcar 200 por padrão:** não corresponde à cartilha e deixaria concluir sem avaliar.
- **Tratar o não marcado como zero:** uma competência esquecida viraria zero para o aluno.
- **Atributo `title`:** não aparece no teclado nem no toque.

## Consequências

- Depois de marcar uma nota, dá para trocar, mas não voltar a deixar a competência sem nota.
- No toque, ler a descrição de um nível também marca a nota.
- Falta o teste com o NVDA.
