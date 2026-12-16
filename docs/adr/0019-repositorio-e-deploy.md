# ADR 0019: Estrutura do repositório e deploy

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Infraestrutura
- **Decisões relacionadas:** ADR 0006, 0009, 0010, 0011, 0012, 0014, 0015, 0016, 0017

## Contexto

O repositório novo ainda só tem documentação. O sistema antigo não tinha `.gitignore` e versionava o `db.sqlite3` e a pasta de mídia, com dados de alunos. A hospedagem é uma instância de 2 GB do Amazon Lightsail em São Paulo (ADR 0015), começando no plano gratuito da AWS. O repositório será público, o que libera de graça no GitHub a proteção de branch com checks obrigatórios, a aprovação manual em Environments e os Environment secrets, mas exige que nenhum segredo entre no Git. O autor quer usar o projeto para aprender AWS.

## Decisão

**Repositório**

- Público, com licença MIT (arquivo `LICENSE`). O autor dos commits continua sendo o Gmail da conta; o histórico não será reescrito. O repositório antigo `Projeto-TCC` continua privado.
- Um pacote só em `src/redawrite/`, com `config/` e os módulos dentro, em vez de `src/config` e `src/apps`. O import-linter 2.17 usa `redawrite` como `root_package`.
- uv com `uv.lock`, Python 3.13 (ADR 0016), `django-environ` e settings `base`, `dev`, `prod` e `test`. O `prod` falha se não houver `SECRET_KEY`. `argon2-cffi` declarado no `pyproject.toml` (ADR 0017).
- `.gitattributes` forçando LF. `.gitignore` cobrindo `*.sqlite3`, mídia, `.env*` e `dist`.
- pre-commit com gitleaks, `detect-private-key` e `check-added-large-files`.
- SECURITY.md, secret scanning, push protection e "Private vulnerability reporting" ligados.

**Contêineres**

- Docker Compose com:
  - Caddy, com HTTPS automático;
  - a aplicação em `python:3.13-slim-trixie`, com gunicorn `-w 2`, usuário sem privilégios e WhiteNoise para os arquivos estáticos;
  - `postgres:18-trixie`, com o volume em `/var/lib/postgresql`.
- O compose de produção tem `env_file`, redes, `POSTGRES_PASSWORD` e `depends_on` com `condition: service_healthy`, inclusive no serviço de migração.
- Healthcheck em `/healthz` com `python -c` e `urllib` (a imagem slim não tem curl), com `localhost` em `ALLOWED_HOSTS`.
- `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, para não entrar em loop de redirect atrás do Caddy.
- PDFs servidos por `FileResponse` a partir de um volume privado. `X-Accel-Redirect` com `handle_response` do Caddy só se a carga pedir.
- Segredos num `.env` com `chmod 600` no servidor, sem Docker secrets. O Parameter Store do SSM entra na fase 2.
- CSP em modo report-only desde o primeiro commit (ADR 0017 e revisão do ADR 0013).

**CI e deploy**

- Jobs do CI: testes (ADR 0016), segredos (gitleaks) e imagem.
- A imagem é publicada no GHCR como pacote público, com a tag do SHA, e o servidor a baixa sem token. Ela não contém segredos, que ficam no `.env` do servidor. O deploy espera aprovação manual no Environment `production` e depois entra por SSH com uma chave restrita a um comando forçado.
- A porta 22 fica aberta, porque os runners do GitHub saem de IPs variáveis, mas só aceita chave e tem fail2ban.
- Rollback para a imagem anterior se o healthcheck falhar. Por isso toda migração segue expand e contract, para que a versão anterior funcione com o schema novo.
- Rodar o `deploy.sh` da máquina do autor continua como plano B.

**Instância e operação**

- Instância de 2 GB com swap e atualizações automáticas (`unattended-upgrades`).
- Backup: `pg_dump` diário cifrado com age, enviado ao S3 Standard com expiração em 90 dias (retenção total de 90 dias, por causa da LGPD), mais o snapshot do Lightsail. Um teste de restauração antes do primeiro usuário real.
- Monitoramento: alarmes do Lightsail e alerta do AWS Budgets em US$ 5. MFA na conta AWS e no GitHub.
- Antes do fim do plano gratuito (6 meses), migrar para o plano pago, ou a conta é fechada.

**Fase 2 (aprendizado de AWS)**

- SSM com ativação híbrida e OIDC do GitHub para IAM, fechando a porta 22.
- Opcionalmente, ECR no lugar do GHCR.

## Consequências

**Positivas**

- Nenhum dado de aluno nem segredo entra no Git, ao contrário do sistema antigo.
- Repositório público dá proteção de branch, aprovação de deploy e Environment secrets sem custo.
- Deploy reprodutível por imagem com SHA, com aprovação e rollback.
- O custo fica na instância mais um ou dois dólares de backup.

**Negativas**

- A porta 22 exposta exige cuidado (só chave, fail2ban) até a fase 2.
- O rollback automático só é seguro se toda migração for compatível com a versão anterior, o que pede disciplina.
- Banco, aplicação e proxy na mesma instância: uma falha da máquina derruba tudo (aceito no ADR 0009).
- Qualquer pessoa pode baixar a imagem, então um segredo que entrar nela por engano fica exposto; o gitleaks e a revisão do Dockerfile cuidam disso.

## Como medir (fitness functions)

- gitleaks não acha segredos no CI nem no pre-commit.
- O healthcheck responde após cada deploy, ou o rollback acontece.
- O teste de restauração do backup funciona antes do primeiro usuário real.
- O gasto mensal fica abaixo do alerta do Budgets.

## Referências

- Documento de estrutura do repositório e deploy (com revisão): https://claude.ai/artifact/XSjr6vDKBrDdSKKrXXeSKD
- GitHub, ambientes de deploy: https://docs.github.com/actions/deployment/targeting-different-environments/using-environments-for-deployment
- Caddy: https://caddyserver.com/docs/
- WhiteNoise: https://whitenoise.readthedocs.io/
- uv: https://docs.astral.sh/uv/

## Revisões

- 2026-12-12: pendências resolvidas (decisões do Edwu): Python 3.13 em vez de 3.14, e imagem pública no GHCR, sem token no servidor.

## Revisões

- O escopo do monitoramento foi detalhado no [ADR 0040](0040-escopo-do-monitoramento.md).
