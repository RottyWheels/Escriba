# Escriba

Plataforma de apoio à correção de redações no modelo do ENEM. O professor cria
turmas e atividades, o aluno envia a redação (texto ou PDF) e o professor corrige
com marcadores, comentários e notas por competência.

Esta é a reformulação, feita do zero, do sistema apresentado no TCC do IFBA em 2023.
Hoje o projeto pessoal tem os módulos principais prontos:

- **Contas e turmas:** cadastro de aluno e professor, login por email com verificação, MFA
  obrigatório para professor e administrador, aprovação de professores, turmas com código
  e pedido de entrada aprovado pelo professor, exclusão de conta (LGPD) e trilha de
  auditoria.
- **Atividades:** prazos, turmas e textos motivadores.
- **Redações:** envio em texto ou PDF, com o PDF limpo num processo isolado, rascunho
  automático e reescrita depois da correção, com comparação das versões.
- **Correção:** marcadores, comentários e notas das cinco competências, sobre o texto ou
  sobre o PDF (PDF.js), só depois do prazo da atividade. O professor acompanha as notas por
  turma e pode baixá-las em planilha.
- **Mensagens:** todos os textos passam pelo i18n do Django, com o catálogo `pt_BR`.
- **Denúncia e páginas públicas:** canal de denúncia e contato, também para quem não tem
  conta, e páginas de termos, privacidade e segurança e riscos (ECA Digital), ainda em
  rascunho. A fila destaca o prazo de resposta de 15 dias, e dois comandos apagam as
  denúncias e os eventos de auditoria com o prazo de guarda vencido (ADR 0026).

Os testes ponta a ponta (E2E) com Playwright e axe-core cobrem os fluxos principais. O
deploy no Lightsail fica por último; nele, os dois comandos de exclusão passam a rodar
uma vez por dia.

## Documentação

- [`docs/adr/`](docs/adr/README.md): as decisões de arquitetura (ADRs) e as revisões
  de cada uma.
- [`docs/diario.md`](docs/diario.md): o diário de desenvolvimento, dia a dia.
- [`CHANGELOG.md`](CHANGELOG.md): o que mudou em cada etapa.
- [`docs/avaliacao-de-riscos.md`](docs/avaliacao-de-riscos.md): a avaliação de riscos
  do ECA Digital, ainda em rascunho.

## Decisões de arquitetura

As decisões estão registradas como ADRs em [`docs/adr/`](docs/adr/README.md). Em resumo:

- monólito modular em Django 6.1 (ADR 0011 e 0012);
- PostgreSQL 18 em todos os ambientes, inclusive nos testes (ADR 0014);
- templates do Django com HTMX, Alpine.js e Tailwind CSS 4 (ADR 0013);
- pytest contra PostgreSQL, import-linter e CI no GitHub Actions (ADR 0016);
- deploy com Docker Compose e Caddy no Amazon Lightsail (ADR 0015 e 0019).

## Estrutura

```
src/escriba/
  config/          settings (base, dev, test, prod), urls, wsgi
  nucleo/          auditoria e autorização transversal (abaixo de todos)
  contas/          usuários, turmas e vínculo aluno-turma
  atividades/      atividades, prazos e textos motivadores
  redacoes/        envio da redação
  correcao/        marcadores, comentários, notas e visualizador do PDF
  denuncias/       canal de denúncia e contato
  locale/          catálogo de mensagens (pt_BR)
  templates/       template base
  static/          CSS gerado, fontes, imagens e JavaScript
  static_src/      entrada do Tailwind
tests/             testes (pytest e Vitest)
e2e/               testes ponta a ponta (Playwright e axe-core)
scripts/           utilitários (Tailwind, PDF.js, axe-core e catálogo de mensagens)
docs/              ADRs, diário e avaliação de riscos
```

Cada módulo expõe sua interface pública em `servicos.py`. Um módulo não importa os
modelos de outro, e as dependências só vão de cima para baixo
(`denuncias → correcao → redacoes → atividades → contas → nucleo`). O import-linter confere isso
a cada mudança (contratos no `pyproject.toml`).

## Como rodar

Só precisa do [Docker](https://docs.docker.com/get-docker/) (no Windows, o Docker
Desktop). Python, uv, PostgreSQL e Tailwind rodam dentro dos contêineres.

```bash
docker compose up --build
```

Isso sobe três serviços:

- `db`: PostgreSQL 18;
- `web`: a aplicação em http://localhost:8000, que aplica as migrações ao subir e
  recarrega sozinha quando um arquivo Python ou um template muda;
- `tailwind`: regera o CSS a cada mudança nos templates.

O `/healthz` responde se a aplicação e o banco estão de pé. Para parar, `Ctrl+C` ou
`docker compose down`. Os dados do banco ficam num volume; `docker compose down -v`
apaga tudo.

Depois de mudar o `pyproject.toml` ou o `uv.lock`, rode `docker compose build`.

O projeto se chamava RedaWrite (ADR 0021). Se você já tinha o ambiente com o nome antigo,
o Compose agora cria um projeto novo (`escriba-dev`), com banco vazio. Os dados antigos
ficam no volume `redawrite-dev_db-dados`; quando não precisar mais deles, apague com
`docker volume rm redawrite-dev_db-dados`. Um `.env` antigo com `POSTGRES_DB=redawrite`
continua funcionando, mas troque para `escriba` para seguir o `.env.example`.

No Linux, para os arquivos criados nos contêineres (como migrações) ficarem com o seu
usuário: `DEV_UID=$(id -u) DEV_GID=$(id -g) docker compose up --build`.

O arquivo `.env` é opcional: os padrões já funcionam. Para mudar algo, copie
`.env.example` para `.env`. O `.env` nunca vai para o Git.

### Acessar o banco de fora

Por padrão o banco não publica porta nenhuma, para não brigar com um PostgreSQL
instalado na máquina. Para um terminal SQL, use
`docker compose exec db psql -U escriba`. Para um cliente gráfico (ou para rodar sem
Docker), crie um `compose.override.yaml` na raiz, que o Git ignora:

```yaml
services:
  db:
    ports:
      - "127.0.0.1:54320:5432"
```

No Windows, se a porta der "acesso a um soquete proibido pelas permissões", ela está
numa faixa reservada pelo Hyper-V/WSL ou já em uso. Confira as faixas reservadas com
`netsh interface ipv4 show excludedportrange protocol=tcp` e escolha outra porta.

### Primeiro acesso

O sistema começa vazio. Crie o primeiro administrador com `criar_administrador` (abaixo);
o `createsuperuser` do Django não serve, porque não marca o email como verificado. No
primeiro login, o administrador precisa ativar a verificação em duas etapas (TOTP) num
aplicativo autenticador. Depois, cadastre os campi e aprove os professores pelo painel.
Se o único administrador perder o autenticador e os códigos de recuperação, rode
`python manage.py recuperar_administrador --email ...` no servidor. Em desenvolvimento, os emails (verificação, recuperação de senha) aparecem
no log do serviço `web`: `docker compose logs -f web`.

### Depois de um `git pull`

O serviço `web` aplica as migrações só quando o contêiner sobe; o `runserver` recarrega o
código novo, mas não migra o banco. Se o pull trouxe migrações, a tela que usa a tabela
nova responde com erro 500 (`relation "..." does not exist` no log). Aplique com:

```bash
docker compose exec web python manage.py migrate
```

ou reinicie o serviço com `docker compose restart web`. O `showmigrations` mostra o que
falta (`[ ]`).

Se o pull trouxe mudanças no catálogo de mensagens (`.po`), reinicie o `web` também: o
`.mo` é compilado quando o contêiner sobe.

### Comandos do Django

```bash
docker compose run --rm web python manage.py makemigrations
docker compose run --rm web python manage.py criar_administrador --email voce@exemplo.com --nome "Seu nome"
docker compose run --rm web python manage.py excluir_denuncias_vencidas --dry-run
docker compose run --rm web python manage.py expurgar_auditoria --dry-run
docker compose run --rm web python manage.py expurgar_rascunhos --dry-run
docker compose run --rm web python manage.py expurgar_contas_nao_confirmadas --dry-run
docker compose run --rm web python manage.py enviar_resumo_diario --dry-run
docker compose run --rm web python manage.py shell
```

## Testes e verificações

```bash
docker compose run --rm web pytest                 # testes
docker compose run --rm web pytest --cov           # com cobertura (mínimo de 80% de ramos)
docker compose run --rm web ruff check .           # lint
docker compose run --rm web ruff format .          # formatação
docker compose run --rm web lint-imports           # fronteiras entre módulos
docker compose run --rm web python manage.py makemigrations --check --dry-run
docker compose run --rm web sh scripts/mensagens.sh  # catálogo de mensagens (.po)
```

O `scripts/mensagens.sh` regera o `.po` em `src/escriba/locale/`. Depois de mudar um texto
para o usuário, rode e faça commit do `.po` junto; o CI falha se ele estiver desatualizado.

As funções puras de JavaScript têm testes no Vitest, que rodam fora do Docker, com o
Node 24:

```bash
npm ci
npm test
```

Os testes ponta a ponta (E2E) usam o Playwright com o Chromium e rodam o axe-core
(WCAG 2.1 A e AA) em cada tela principal. Ficam em `e2e/`, fora da suíte comum, e têm
um serviço próprio no compose, com o navegador dentro da imagem:

```bash
docker compose --profile e2e run --rm e2e
```

O CI (`.github/workflows/ci.yml`) roda tudo isso, mais o E2E num job próprio, o
`check --deploy` com as settings de produção, o build do Tailwind, o build das imagens
e o gitleaks.

### Sem Docker (opcional)

Com o [uv](https://docs.astral.sh/uv/) instalado e o banco do compose publicado na
porta 54320 (veja "Acessar o banco de fora"), copie `.env.example` para `.env` e rode:

```bash
uv sync
uv run python scripts/tailwind.py build
uv run python manage.py migrate
uv run python manage.py runserver
uv run pytest --reuse-db
uv run pre-commit install    # ganchos: gitleaks, chave privada, arquivos grandes, ruff
```

## Imagem

O `Dockerfile` tem dois alvos: `dev`, usado pelo compose, e `prod`, com só as
dependências de runtime, o CSS gerado, os estáticos coletados, gunicorn com 2 workers,
usuário sem privilégios e healthcheck em `/healthz`. A imagem não leva segredos: em
produção, `SECRET_KEY`, `DATABASE_URL` e `ALLOWED_HOSTS` vêm do ambiente (ADR 0019).

## Segurança

Veja [SECURITY.md](SECURITY.md) para relatar uma vulnerabilidade.

## Licença

[MIT](LICENSE).
