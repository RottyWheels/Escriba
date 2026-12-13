# ADR 0016: Estratégia de testes e integração contínua

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Prática de engenharia
- **Decisões relacionadas:** ADR 0001, 0002, 0003, 0005, 0006, 0007, 0011, 0012, 0013, 0014

## Contexto

A testabilidade é uma das três características motoras (ADR 0003). O sistema antigo não tinha nenhum teste, e as falhas mais graves achadas na análise eram de autorização: views sem checagem de dono e um aluno que conseguia alterar a própria nota. O novo sistema usa Django (ADR 0012), PostgreSQL 18 (ADR 0014) com restrições no banco (ADR 0002) e uma tela de correção em JavaScript com PDF.js (ADR 0013). Precisa cumprir WCAG 2.1 AA (RNF12) e LGPD (RNF13). O repositório é público no GitHub, o que dá GitHub Actions sem custo.

## Decisão

**Testes de backend**

- pytest com pytest-django, sempre contra um PostgreSQL 18 real, nunca SQLite. model-bakery para dados de teste.
- Uma única meta de cobertura: `fail_under = 80` com `branch = true`. Sem metas por módulo e sem diff-cover.
- `LoginRequiredMiddleware` como padrão: toda view exige login, e as públicas são marcadas com `@login_not_required`.
- **Matriz de autorização:** para cada view e cada perfil, a matriz guarda o código HTTP esperado: 404 para objeto de outro usuário, 403 para perfil sem permissão, 302 para o login quando anônimo. Um teste percorre o urlconf e falha se alguma view não declarar sua política.
- Testes das restrições do banco (`UniqueConstraint`, `CheckConstraint`), da exclusão de conta (LGPD, incluindo os PDFs) e dos eventos de auditoria (mudança de nota, aprovação de professor).
- Segurança: payloads de XSS nos comentários dos marcadores; varredura por `|safe`, `mark_safe` e `csrf_exempt` com lista de exceções; `Client(enforce_csrf_checks=True)` nos testes de formulário.
- ruff com as regras S no lugar de bandit e semgrep.

**Testes de frontend**

- Vitest só para funções puras (cálculo de posições, normalização de coordenadas). O jsdom não calcula layout, então o resto vai para o E2E.
- Cinco testes E2E com pytest-playwright, com axe-core injetado (`page.add_script_tag` e `axe.run`) e `DJANGO_ALLOW_ASYNC_UNSAFE=true`. Incluem navegação só por teclado e a verificação do RNF12 (marcador não identificado só por cor).
- Verificação manual com o leitor de tela NVDA antes de deploys que mudem as telas de marcação.

**Integração contínua (GitHub Actions)**

- Job `check`: ruff, `lint-imports`, `makemigrations --check`, `check --deploy` em passo separado com as configurações de produção, e pytest com cobertura.
- Job `frontend`: Vitest e build do Tailwind, publicando o CSS como artefato.
- Job `e2e`: só em pull requests e na `main`.
- `pytest -n auto` (pytest-xdist) só no CI; `--reuse-db` só localmente.
- Actions fixadas por SHA. Dependabot para actions, uv e npm. pip-audit semanal é opcional.
- A `main` é protegida por ruleset exigindo os jobs acima.

**Versões de referência (dez/2026):** Python 3.13 em todos os jobs (o pytest-playwright declara suporte até o 3.13), pytest 9.2.0, pytest-django 4.14.0, pytest-xdist 3.9.0, model-bakery 1.25.1, ruff 0.17.7, import-linter 2.17, Vitest 5.1.2, Playwright 1.66.0, axe-core 4.14.1.

## Consequências

**Positivas**

- A falha central do sistema antigo (view sem checagem de dono) passa a quebrar o CI: uma view nova sem política declarada não passa.
- As regras de integridade (ADR 0002) são testadas no mesmo banco de produção.
- Acessibilidade tem verificação automática em cada pull request, além da manual.
- Custo zero de CI enquanto o repositório for público.

**Negativas**

- Os testes exigem um PostgreSQL rodando, localmente e no CI.
- Os testes E2E são lentos e podem ser instáveis; por isso ficam em cinco e não rodam em todo push.
- axe-core não pega todos os problemas de acessibilidade; o teste com NVDA continua manual.
- Não há teste de regressão visual.

## Pendências

- Incluir o Django 6.2 na matriz do CI quando sair o alfa.

## Como medir (fitness functions)

- O CI fica verde na `main`, com cobertura de ramos acima de 80%.
- O teste do urlconf não encontra nenhuma view sem política de autorização.
- axe-core não aponta violações nos testes E2E.

## Referências

- Documento de análise de testes e CI (com revisão): https://claude.ai/artifact/VX1xt4KSpBHJedX61Th9ww
- pytest-django: https://pytest-django.readthedocs.io/
- Playwright para Python: https://playwright.dev/python/
- axe-core: https://github.com/dequelabs/axe-core

## Revisões

- 2026-12-12: pendência resolvida: Python 3.13 em todo o projeto, por compatibilidade com o pytest-playwright (decisão do Edwu).
- 2026-12-13: o Vitest 5.1.2 entra com `package.json` privado na raiz e testes em `tests/js/`, rodando no job `frontend` com Node 24 só no CI. O E2E com Playwright e axe-core continua pendente (decisão do Edwu, ADR 0024).
- 2026-12-13: o CI confere se o catálogo de mensagens `.po` está em dia e compila o `.mo`; testes de varredura barram erro de regra sem código e texto para o usuário fora do gettext (decisão do Edwu, ADR 0025).
- 2026-12-13: os cinco testes E2E estão em `e2e/`, com Playwright 1.66.0, Chromium headless e axe-core 4.14.1 (WCAG 2.1 A e AA), TOTP real e navegação só por teclado no marcador do texto e na denúncia. Rodam no serviço `e2e` do compose (perfil `e2e`) e num job `e2e` do CI, com trace e screenshot guardados quando falham. As 14 decisões de implementação estão no ADR 0027. Continuam pendentes a verificação manual com o NVDA e as frases do allauth que aparecem em inglês, como "sign in" no cadastro (decisão do Edwu, ADR 0027).
