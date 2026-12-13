# ADR 0020: Conformidade com o ECA Digital

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Privacidade e proteção de crianças e adolescentes
- **Decisões relacionadas:** ADR 0005, 0006, 0007, 0017, 0018

## Contexto

O ECA Digital (Lei 15.211/2025) está em vigor desde 17/03/2026, regulamentado pelo Decreto 12.880/2026 e fiscalizado pela ANPD, que passa a fiscalizar de fato a partir de 18/03/2027. A lei vale para produtos de tecnologia direcionados a crianças e adolescentes ou de acesso provável por eles (art. 1). O RedaWrite é feito para alunos do ensino médio do IFBA, com idade mínima de 12 anos (ADR 0017), então é direcionado a adolescentes.

O Guia de Fornecedores da ANPD (v1.0, out/2026) diz que ser gratuito não afasta a lei (p. 14), que plataformas estritamente educativas podem ter tratamento diferenciado só caso a caso (p. 10) e que uma plataforma escolar com fórum de alunos não é rede social (exemplo 1). Não há isenção por tamanho; o art. 39 só modula as obrigações.

O RedaWrite não é rede social, não tem conteúdo restrito por idade, não tem compras, anúncios, recomendações nem localização. Ficam de fora, portanto: a vinculação da conta de menores de 16 a um responsável (art. 24), a verificação de idade sem autodeclaração a cada acesso (art. 9), o relatório semestral de transparência (art. 31, acima de 1 milhão de usuários menores) e as obrigações de lojas de aplicativos (art. 12).

A avaliação completa, que não é parecer jurídico, está no documento "ECA Digital e o RedaWrite".

## Decisão

- **Toda conta de aluno é tratada como conta de adolescente.** O sistema não coleta data de nascimento nem comprova idade; aplica os padrões mais protetivos a todos os alunos (art. 7 e art. 17, §4; Decreto art. 14, II).
- **Aferição de idade pelo contexto escolar**, proporcional ao risco (Decreto art. 24, I): o professor só entra depois de aprovado pelo administrador (ADR 0017), e o aluno só entra na turma depois de aprovado pelo professor da turma (decisão do Edwu, 2026-12-12). O aluno declara ter 12 anos ou mais ao aceitar os termos; menores de 12 não podem ter conta.
- **Base legal para dados de adolescentes:** as hipóteses dos arts. 7 e 11 da LGPD, com prevalência do melhor interesse (Enunciado CD/ANPD nº 1/2023), sem consentimento dos pais.
- **Padrões protetivos:** nada público; redação visível só ao autor e ao professor da turma; aluno não vê colegas nem fala com eles; sem perfilamento nem anúncios (art. 22 e 26).
- **Sem uso compulsivo nem padrões enganosos** (art. 8, IV e art. 18, §2): sem rankings públicos, sequências de dias, notificações de engajamento ou rolagem infinita (ADR 0005).
- **Supervisão parental proporcional** (art. 16 a 18): sem painel para responsáveis, porque o sistema não tem os recursos que essas ferramentas controlam. O responsável usa o canal de contato para pedir acesso aos dados ou a exclusão da conta.
- **Canal de denúncia e contato** (art. 28 a 30): qualquer usuário, ou responsável sem conta, pode reportar violação de direitos, como um comentário abusivo. A denúncia identifica quem envia (art. 29, §2), recebe resposta e entra na auditoria (ADR 0007).
- **Avaliação de riscos com resumo público** (art. 8, I; Decreto art. 47): um documento curto no repositório, que também serve de relatório de impacto da LGPD. Ela registra o risco próprio do sistema, um adulto (o professor) que comenta textos de menores, e suas mitigações: aprovação do professor, auditoria e canal de denúncia.
- **Informação clara:** política de privacidade, termos e resumo da avaliação de riscos numa página pública, em linguagem para adolescentes.

## Consequências

**Positivas**

- O sistema nasce conforme, antes de a ANPD começar a fiscalizar.
- Nenhum dado extra é coletado para aferir idade.
- A aprovação do aluno na turma também impede que estranhos entrem nas turmas.

**Negativas**

- O professor ganha uma tarefa: aprovar os alunos da turma.
- Canal de denúncia, página pública e avaliação de riscos precisam ser escritos e mantidos.
- A aferição pelo contexto escolar não é um dos métodos listados pela ANPD; se o guia final exigir outro método, este ADR será revisto.
- Se o IFBA adotar o sistema oficialmente, o instituto passa a ser o controlador, e a análise deve ser refeita com o jurídico dele.

## Como medir (fitness functions)

- Teste: aluno com entrada pendente ou recusada não vê nada da turma.
- Teste: toda conta de aluno nova nasce com os padrões protetivos, sem opção de torná-los menos protetivos.
- A avaliação de riscos está publicada e é revista a cada mudança de funcionalidade que afete alunos.
- Toda denúncia tem resposta registrada na auditoria.

## Referências

- Documento "ECA Digital e o RedaWrite" (não é parecer jurídico): https://claude.ai/artifact/UNDCT8FKodhRWBv3D5mmar
- Lei 15.211/2025: https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/Lei/L15211.htm
- Decreto 12.880/2026: https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d12880.htm
- ANPD, ECA Digital: https://www.gov.br/anpd/pt-br/assuntos/eca-digital
- ANPD, Guia de Fornecedores de Produtos ou Serviços de TI (v1.0, out/2026)
- ANPD, Mecanismos confiáveis de aferição de idade: orientações preliminares (mar/2026)

## Revisões

- 2026-12-12: o aluno entra na turma pelo código de 8 caracteres que o professor repassa, e não escolhendo numa lista; o professor continua aprovando cada entrada. Assim o aluno não vê a lista de turmas nem os nomes dos professores, e quem não tem o código não chega à turma (decisão do Edwu).
- 2026-12-13: canal de denúncia, páginas públicas (`/termos/`, `/privacidade/` e `/seguranca-e-riscos/`) e o rascunho da avaliação de riscos (`docs/avaliacao-de-riscos.md`) implementados; os textos legais são rascunhos até a revisão final (decisão do Edwu, ADR 0026).
- 2026-12-13: o canal de denúncia responde em até 15 dias, e as denúncias ficam guardadas por 5 anos depois de respondidas; as páginas públicas e a avaliação de riscos passam a dizer isso, ainda como rascunho (decisão do Edwu, ADR 0026).
