# ADR 0007: Auditabilidade

- **Status:** Aceita
- **Data:** 2026-12-12
- **Categoria (Richards & Ford):** Transversal
- **Papel:** Complementar
- **Requisitos relacionados:** RN07, RS06, RF30, RN15

## Contexto

As regras pedem registros de quem fez o quê e quando: o horário do primeiro envio (RN07), o autor e a data de cada marcador (RS06) e a aprovação das contas de professor (RF30, RN15). Em contestação de nota, o professor precisa mostrar o que marcou e quando.

## Decisão

Registros de redação, correção, marcador e aprovação de conta guardam autor e data preenchidos pelo servidor, nunca vindos do navegador.

## Consequências

**Positivas**

- Contestação de nota tem base em dados confiáveis.
- A aprovação de professores fica rastreável.

**Negativas**

- Mais colunas e registros no modelo.
- Interage com a privacidade: dados de autoria também são dados pessoais.

## Como medir (fitness functions)

- Todo registro de redação, correção, marcador e aprovação tem autor e data preenchidos pelo servidor.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de características arquiteturais: https://claude.ai/artifact/V72uUezWcaxvGEkop2Ug4R · Requisitos: https://claude.ai/artifact/A2AdpfEKo1jRa8aYsERW3k

## Revisões

- 2026-12-12: pelo ADR 0020 (ECA Digital), a trilha de auditoria passa a registrar também a entrada do aluno na turma (pedido, aprovação e recusa), as denúncias com sua resposta, e o acesso do professor às redações. É a forma de mostrar como o risco de um adulto comentar textos de menores é acompanhado.
- 2026-12-13: a trilha ganha os eventos `administrador_criado`, `aluno_turma_removida`, `conta_excluida`, `mfa_falhou`, `mfa_codigos_regenerados` e `atividade_prazo_alterado`. O `login_falhou` guarda só o id da conta tentada, quando ela existe, e nunca o email digitado; a redefinição do MFA pelo `/admin/` é gravada como `mfa_desativado`, com o administrador como ator (decisão do Edwu, ADR 0022).
- 2026-12-13: a trilha ganha `redacao_acessada`, gravado quando o professor abre a redação de um aluno (a lista, que mostra só nomes, e o aluno abrindo a própria não geram evento), e `redacao_pdf_acessado`, gravado em todo download do PDF, de quem quer que seja. O envio e a edição da redação não são auditados; o autor e as horas ficam nas colunas da própria redação (decisão do Edwu, ADR 0023).
- 2026-12-13: a trilha ganha `nota_alterada`, gravado quando alguma das cinco notas muda (só o comentário não conta), sem os valores e com a correção como alvo. A tela de correção grava `redacao_acessada`, e o visualizador do PDF, que lê a rota do PDF, grava `redacao_pdf_acessado` a cada abertura (decisão do Edwu, ADR 0024).
- 2026-12-13: a trilha ganha `denuncia_registrada` (ator: quem enviou, ou nenhum se não tem conta) e `denuncia_respondida` (ator: o administrador), os dois com a denúncia como alvo e sem o relato nem a resposta (decisão do Edwu, ADR 0026).
