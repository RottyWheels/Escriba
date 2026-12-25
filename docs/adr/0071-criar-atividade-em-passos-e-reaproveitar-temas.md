# ADR 0071: Criar atividade em passos e reaproveitar temas

- **Status:** Proposta (o fluxo foi combinado em 25/12/2026; as escolhas de implementação aguardam a revisão do responsável pelo projeto)
- **Data:** 2026-12-25
- **Tipo:** Produto, dados e privacidade
- **Decisões relacionadas:** ADR 0017 e 0018 (substitui em parte: banco de textos, escopo do texto motivador e posição digitada), 0068 (substitui o limite de 200 textos), 0025, 0037, 0060

## Contexto

Na tela de atividade, o professor escolhia os textos motivadores só pelo título, digitando um número de ordem em cada um, e precisava criá-los antes em outra tela. O que se repete de uma turma para outra é o tema inteiro (frase e textos), não um texto solto.

## Decisão

1. **A atividade nova é criada em três passos:** temática, tema (um existente ou um novo) e turmas com prazo.
2. **A temática é uma lista fixa** guardada na atividade: Cidadania e direitos, Cultura, Educação, Infraestrutura, Meio ambiente, Saúde pública, Segurança pública, Tecnologia, Trabalho e economia e Outros. É obrigatória nas atividades novas. As antigas ficam "Sem temática" e podem ganhar uma pela edição, mesmo depois de abertas.
3. **O banco de textos motivadores (RF34) sai do sistema.** Os textos são escritos na própria atividade, e reaproveitar é copiar o tema inteiro de uma atividade anterior. Copiar não muda o original.
4. **Os temas de outros professores aparecem depois que a atividade deles abre,** separados dos próprios e sem o nome de quem criou. Vale para qualquer professor aprovado, com título, temática, textos e imagens, inclusive das atividades anteriores a este ADR.
5. **A atividade pode abrir na hora ou em data agendada.**

## Escolhas de implementação

- Não há tabela nova: um tema é o tema e os textos de uma atividade.
- O registro de um texto não é alterado depois de gravado. Mudar o conteúdo cria outro; atividades do mesmo professor com o texto igual usam o mesmo registro, e a cópia de outro professor é sempre um registro novo, com arquivo próprio para a imagem.
- Texto que sai de uma atividade e que nenhuma outra usa é apagado, com a imagem. Os textos do antigo banco que nunca foram usados ficam no banco de dados, fora das telas, e não contam na cota.
- A cota de 500 MB passa a somar só as imagens dos textos em uso. O limite de 200 textos por professor deixa de existir, e cada atividade leva até **10 textos**.
- Temas idênticos (mesma temática, frase e textos) aparecem uma vez só. Cada grupo mostra até 60; a busca acha os demais.
- Um envio continua limitado a 12 MB (ADR 0060). A tela avisa quando as imagens juntas passam de 11 MB, e as outras entram pela edição.
- O passo a passo e a prévia "como o aluno vê" usam JavaScript; sem ele, o formulário aparece inteiro e funciona.
- A política de privacidade passa a dizer que o tema aberto pode ser visto e copiado por outros professores.

## Alternativas consideradas

- **Manter o banco de textos e só mostrar o conteúdo na escolha:** resolvia a escolha às cegas, mas mantinha duas telas para uma tarefa.
- **Criar uma tabela de temas:** daria um lugar próprio para o tema, à custa de migrar as atividades e manter duas fontes do mesmo texto.
- **Mostrar os temas de outros professores antes de a atividade abrir:** revelaria o tema antes da hora para quem pode avisar os alunos.
- **Temática livre:** geraria grafias diferentes do mesmo assunto.

## Consequências

**Positivas**

- O professor lê o que está escolhendo e cria a atividade numa tela só.
- Um tema bom serve a outras turmas e a outros professores.

**Negativas**

- Todo professor aprovado lê os textos e imagens das atividades já abertas de todos. A autorização da imagem deixa de ser só de quem é da turma.
- A tela não traz mais um lugar para guardar um texto sem atividade.
- A lista de temas carrega os textos de todas as atividades visíveis; com muito volume, vai precisar de paginação no banco.

## Como medir (fitness functions)

- `tests/test_telas_atividades.py`, `tests/test_servicos_atividades.py`, `tests/test_matriz_autorizacao.py`, `tests/test_cota_de_textos.py` e `e2e/test_turma_atividade_e_envio.py`.
