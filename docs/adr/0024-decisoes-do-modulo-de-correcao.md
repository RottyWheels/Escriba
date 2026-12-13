# ADR 0024: Decisões de implementação do módulo de correção

- **Status:** Aceita
- **Data:** 2026-12-13
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0007, 0011, 0013, 0016, 0017, 0018, 0023

## Contexto

O módulo de correção (RF20 a RF29, RF32 e RF33) foi implementado a partir dos ADRs 0013, 0017 e 0018. Pelo caminho, 16 escolhas foram feitas no código sem estarem escritas em nenhum ADR. Elas foram listadas para revisão, e o Edwu aprovou todas como estão implementadas em 2026-12-13.

## Decisão

As decisões abaixo valem como estão no código (decisão do Edwu, 2026-12-13).

**Modelo e banco** (`src/escriba/correcao/models.py`, migrações `0001` e `0002`)

- Tipos de marcador semeados (sigla, cor, estilo do sublinhado):
  - Ortografia: ORT, `#a8381c`, ondulado;
  - Gramática: GRA, `#1d5c8c`, duplo;
  - Repetição: REP, `#8a5a00`, tracejado;
  - Estrutura: EST, `#4a3d8f`, pontilhado;
  - Argumentação: ARG, `#2e6b4a`, contínuo.
- A correção guarda quem corrigiu (`professor`, `PROTECT`); o professor que exclui a conta é anonimizado.
- No rascunho, as notas podem ser nulas, e `nota_final` fica nula até as cinco existirem. Concluir exige as cinco (CHECK) e grava `concluida_em`.
- Limites: comentário geral com 5.000 caracteres, comentário do marcador com 1.000, trecho digitado com 500.

**Regras** (`src/escriba/correcao/servicos.py`, `politicas.py`)

- Repetição: marca todas as ocorrências da palavra inteira, sem diferenciar maiúsculas; seleção que não é palavra inteira marca só ela; remover uma ocorrência remove o grupo.
- O primeiro marcador ou o primeiro "Salvar rascunho" (mesmo sem notas) passa a redação para "em correção". Correção concluída não é editada: o professor reabre, e o aluno deixa de ver o resultado até nova conclusão.
- Antes da conclusão, o resultado dá 404 ao aluno. O professor vê o resultado como rascunho.
- Área do PDF que passa da borda por arredondamento (até 0,000001) é encolhida para caber.
- Auditoria: `nota_alterada` só quando alguma das cinco notas muda, sem valores, com a correção como alvo; a tela de correção grava `redacao_acessada`; o PDF.js lê a rota do PDF, então cada abertura também grava `redacao_pdf_acessado`.
- PDF marcado (RF33): só para redações em PDF; retângulos vetoriais com o rótulo "N SIGLA" (Helvetica, só ASCII), desenhados num processo isolado igual ao do sanitizador, respeitando rotação e CropBox; arquivo `redacao-corrigida.pdf`.

**Telas e front-end** (`views.py`, templates, `static/js/correcao/`)

- Formulários com mensagem e redirecionamento (PRG) e módulos JavaScript simples, sem HTMX e sem Alpine nesta etapa.
- Sem JavaScript: marca-se digitando o trecho e a ocorrência (busca exata, com maiúsculas) ou a área em porcentagem.
- O destaque das ocorrências (RF23) usa a CSS Custom Highlight API, com a contagem anunciada por `aria-live`.
- A cor dos marcadores na tela vem de uma classe CSS por código do tipo, para não liberar `unsafe-inline`; a cor do banco vale para o PDF marcado.
- Rótulos das competências ("Competência 1: norma escrita" etc.) e a opção "Sem nota".
- Os templates de redações têm links para as rotas de correção; `redacoes.servicos` ganhou `iniciar_correcao`, `concluir_correcao`, `reabrir_correcao`, `desenhar_areas` e `pode_ver_redacoes_recebidas`.

**Dependências** (`scripts/pdfjs.py`, `package.json`, CI)

- PDF.js 6.5.438 baixado do registro do npm e conferido pelo SHA-512, fora do Git, em `PDFJS_CACHE`; só biblioteca, worker, fontes padrão e wasm (sem QuickJS e sem cmaps). Opções `isEvalSupported: false` e `enableXfa: false`; `enableScripting` é do visualizador completo e não se aplica à biblioteca usada.
- Vitest 5.1.2 com `package.json` privado na raiz e testes em `tests/js/`; Node 24 só no CI (`actions/setup-node` fixado por SHA); Dependabot no npm sem trocar de major.

## Consequências

**Positivas**

- As escolhas do módulo estão escritas, com dono e data, e cobertas pelos testes de modelo, serviços, telas, matriz de autorização e Vitest.

**Riscos e limitações aceitos**

- Sem HTMX e Alpine por enquanto: as ações recarregam a página.
- Cada abertura da tela de correção de um PDF gera `redacao_pdf_acessado`, o que enche a trilha.
- PDF com fonte CJK não embutida pode aparecer errado, pela falta dos cmaps.
- Em navegador sem Custom Highlight API, não há destaque das ocorrências.
- A dependência dos templates de redações para as rotas de correção não é vista pelo import-linter.
- Um tipo de marcador novo no banco sem classe CSS aparece em cinza na tela.

**Fica para depois**

- O E2E com Playwright e axe-core do ADR 0016.
- A correção antes do fim do prazo, apontada no ADR 0023, continua permitida.

## Referências

- Lista de decisões do módulo de correção, aprovada pelo Edwu em 2026-12-13 (conversa do projeto).

## Revisões

- 2026-12-13: a correção só começa depois do prazo da atividade (RN10), por decisão do Edwu, e a pendência "correção antes do fim do prazo" está resolvida. Antes do prazo, a tela de correção, marcar, salvar e concluir respondem 403 com a explicação, e a página da redação mostra "Correção disponível após o prazo" no lugar do botão; o professor da turma continua vendo a redação.
- 2026-12-13: três detalhes da regra do prazo aprovados pelo Edwu como estão no código:
  - **Prazo estendido:** se a correção já começou, o texto continua congelado. Se não há marcação, o aluno volta a poder editar até o novo prazo.
  - **Página 403 global:** `templates/403.html` mostra a explicação quando houver uma.
  - **"Ver como o aluno vê":** o professor atual da turma usa esse link sem checar o prazo.
