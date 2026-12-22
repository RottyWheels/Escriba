# ADR 0055: Filtros e páginas em "Redações recebidas"

- **Status:** Aceita (o Edwu pediu a melhoria em 22/12/2026 e delegou as escolhas abaixo, feitas por Claude)
- **Data:** 2026-12-22
- **Tipo:** Produto
- **Decisões relacionadas:** ADR 0017, 0049, 0051

## Contexto

A lista do professor mostrava todas as redações das turmas dele numa página só, com filtro apenas por atividade. Com várias turmas, o aluno em mais de uma (ADR 0049) e as reescritas (ADR 0051), ela cresce e fica difícil achar o que falta corrigir.

## Decisão

1. **Filtros.** Atividade, turma e situação (aguardando correção, em correção, corrigida), que se somam. São escolhidos num formulário e ficam na URL, então a lista filtrada pode ser guardada nos favoritos.
2. **Turmas na lista.** Todas as do professor, arquivadas incluídas e identificadas, porque as redações delas continuam na lista. O filtro usa a turma gravada na redação.
3. **Valor desconhecido.** Um filtro que não existe, ou de outro professor, é ignorado, como já era com a atividade.
4. **Reescritas.** Cada versão continua sendo uma linha, com o número da versão e a própria situação. Filtrar por "aguardando correção" mostra também as reescritas ainda não corrigidas.
5. **Páginas.** 50 redações por página, como nas demais listas. A tela diz quantas há com os filtros atuais, e os links de página mantêm os filtros.
6. **Ordem.** A mesma de antes: prazo da atividade, do mais recente para o mais antigo, depois aluno e versão.
7. **Padrão.** Ao abrir, sem filtro nenhum.

## Alternativas consideradas

- **Abrir já em "aguardando correção".** Esconderia parte das redações de quem só quer consultar.
- **Juntar as versões numa linha.** Esconderia a situação da reescrita.
- **Busca pelo nome do aluno.** Não foi pedida; pode entrar depois no mesmo formulário.

## Consequências

- Corrigir redações tira linhas do filtro "aguardando correção", e um link antigo para a última página pode deixar de existir.
- Falta a conferência visual e com o NVDA.
