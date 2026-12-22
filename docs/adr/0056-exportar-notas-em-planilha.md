# ADR 0056: Exportar notas em planilha

- **Status:** Aceita (o Edwu pediu a melhoria em 22/12/2026 e delegou as escolhas abaixo, feitas por Claude)
- **Data:** 2026-12-22
- **Tipo:** Produto, privacidade e implementação
- **Decisões relacionadas:** ADR 0007, 0017, 0018, 0020, 0028, 0044, 0051

## Contexto

O painel de notas (ADR 0044) mostra as notas, mas o professor precisa levá-las para o diário
da escola ou para as próprias contas. O ADR 0044 deixou a exportação de fora. O arquivo sai do
sistema com dados pessoais de alunos, tratados como adolescentes (ADR 0020), e com textos
digitados por pessoas, que um programa de planilha pode ler como fórmula.

## Decisão

1. **Onde.** Um botão nas duas telas de notas (todas as turmas e uma turma), que exporta o
   recorte dos filtros aplicados. Só aparece quando há nota. É um POST na própria rota, com
   CSRF, porque grava na auditoria e outro site não pode disparar o download.
2. **Quem.** O mesmo do painel: professor aprovado, só das turmas de que é o professor atual.
3. **O que sai.** Uma linha por correção concluída: turma, aluno, matrícula, atividade, prazo,
   data de conclusão, as cinco competências e a nota final. A matrícula entra porque é com ela
   que a nota é lançada e porque separa alunos de mesmo nome; o professor já a vê na tela da
   turma. **Não saem** email, texto ou PDF da redação, marcadores, comentários, ids nem alunos
   sem nota.
4. **Só a primeira versão** de cada redação, como nos painéis (ADR 0051).
5. **Formato .xlsx**, gravado com a biblioteca `openpyxl`. Notas vão como número e datas como
   data, no horário do site.
6. **Injeção de fórmulas.** Todo texto é gravado como célula de texto, nunca como fórmula. O
   que começa como fórmula (`=`, `+`, `-`, `@`, tabulação, quebra de linha e os equivalentes
   de largura dupla) recebe também o prefixo de texto da planilha, sem mudar o valor.
   Caracteres de controle que o formato não aceita são removidos.
7. **Auditoria.** Um evento "Notas exportadas em planilha" por turma que entrou no arquivo, com
   o professor, a turma, o id da atividade filtrada (se houver) e a quantidade de linhas. Guarda
   por 5 anos, como as demais ações (ADR 0028). Nada é registrado quando não há o que exportar.
8. **Sem cópia no servidor.** O arquivo é montado na memória, enviado com `no-store` e tem só a
   data no nome.
9. **Transparência.** A tela avisa que o arquivo leva nome e matrícula, e a política de
   privacidade (ainda rascunho) passa a citar a planilha.

## Alternativas consideradas

- **CSV.** Não pede dependência, mas o Excel em português e em inglês divergem no separador e
  na codificação, e neutralizar fórmulas exige alterar o texto, o que falha se o separador for
  outro.
- **Uma coluna por atividade, uma linha por aluno.** Fica boa para uma turma, mas perde as
  competências e complica o recorte com várias turmas. A tabela longa vira essa visão com uma
  tabela dinâmica.
- **Um evento por aluno exportado.** Encheria a trilha; a turma e a data bastam para saber o
  que saiu.

## Consequências

- O professor passa a ter uma cópia dos dados fora do sistema. O Escriba não controla essa
  cópia: excluir a conta do aluno não o apaga de um arquivo já baixado.
- Dependência nova (`openpyxl`, Python puro, com `et-xmlfile`).
- A trilha do atendimento ao titular não traz esses eventos, porque o alvo é a turma.
- Faltam a conferência visual, com o NVDA e a abertura do arquivo no Excel.
