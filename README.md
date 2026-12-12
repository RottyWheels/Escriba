# RedaWrite

Plataforma de apoio à correção de redações no modelo do ENEM. O professor cria
turmas e atividades, o aluno envia a redação (texto ou PDF) e o professor corrige
com marcadores, comentários e notas por competência.

Esta é a reformulação, feita do zero, do sistema apresentado no TCC do IFBA em 2023.
O projeto está no começo: por enquanto existe só a fundação (estrutura, configuração,
usuário com login por email, testes e CI). As funcionalidades vêm nos próximos passos.

## Decisões de arquitetura

As decisões estão registradas como ADRs em [`docs/adr/`](docs/adr/README.md). Em resumo:

- monólito modular em Django 6.1 (ADR 0011 e 0012);
- PostgreSQL 18 em todos os ambientes, inclusive nos testes (ADR 0014);
- templates do Django com HTMX, Alpine.js e Tailwind CSS 4 (ADR 0013);
- pytest contra PostgreSQL, import-linter e CI no GitHub Actions (ADR 0016);
- deploy com Docker Compose e Caddy no Amazon Lightsail (ADR 0015 e 0019).

## Estrutura

```
src/redawrite/
  config/          settings (base, dev, test, prod), urls, wsgi
  nucleo/          auditoria e autorização transversal (abaixo de todos)
  contas/          usuários, turmas e vínculo aluno-turma
  atividades/      atividades, prazos e textos motivadores
  redacoes/        envio da redação
  correcao/        marcadores, comentários e notas
  templates/       template base
  static_src/      entrada do Tailwind
tests/             testes (pytest)
scripts/           utilitários (build do Tailwind)
docs/adr/          decisões de arquitetura
```

Cada módulo expõe sua interface pública em `servicos.py`. Um módulo não importa os
modelos de outro, e as dependências só vão de cima para baixo
(`correcao → redacoes → atividades → contas → nucleo`). O import-linter confere isso
a cada mudança (contratos no `pyproject.toml`).

## Como rodar

Pré-requisitos: [uv](https://docs.astral.sh/uv/) e Docker (para o PostgreSQL).
O uv baixa o Python 3.13 sozinho, se precisar.

```bash
uv sync                                   # instala as dependências
docker compose up -d                      # sobe o PostgreSQL 18
uv run python scripts/tailwind.py build   # gera o CSS (baixa o CLI do Tailwind)
uv run python manage.py migrate
uv run python manage.py runserver
```

Abra http://localhost:8000. O `/healthz` responde se a aplicação e o banco estão de pé.

O arquivo `.env` é opcional no desenvolvimento: as settings de dev já funcionam com o
`compose.yaml`. Para mudar algo, copie `.env.example` para `.env`. O `.env` nunca vai
para o Git.

Durante o trabalho no visual, deixe o Tailwind regerando o CSS:

```bash
uv run python scripts/tailwind.py watch
```

## Testes e verificações

Com o banco no ar:

```bash
uv run pytest --reuse-db              # testes (--reuse-db só localmente)
uv run pytest --cov                   # com cobertura (mínimo de 80% de ramos)
uv run ruff check . && uv run ruff format --check .
uv run lint-imports                   # fronteiras entre módulos
uv run python manage.py makemigrations --check --dry-run
```

Para ligar os ganchos de pre-commit (gitleaks, chave privada, arquivos grandes, ruff):

```bash
uv run pre-commit install
```

O CI (`.github/workflows/ci.yml`) roda tudo isso, mais o `check --deploy` com as
settings de produção, o build do Tailwind e o gitleaks.

## Segurança

Veja [SECURITY.md](SECURITY.md) para relatar uma vulnerabilidade.

## Licença

[MIT](LICENSE).
