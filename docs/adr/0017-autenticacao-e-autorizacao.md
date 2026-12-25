# ADR 0017: Autenticação, autorização e proteção dos PDFs

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Segurança
- **Decisões relacionadas:** ADR 0001, 0006, 0007, 0011, 0012, 0013, 0015, 0016, 0018, 0068

## Contexto

A segurança é a primeira característica motora (ADR 0001). No sistema antigo, quase nenhuma view checava o dono do objeto, um aluno conseguia alterar a própria nota por POST, as marcações tinham XSS armazenado e qualquer um podia se cadastrar como professor. O novo sistema exige aprovação do administrador para professores, guarda dados de alunos menores (RNF13, ADR 0006) e aceita PDFs enviados pelos alunos, que são um vetor de ataque conhecido (RF31, RNF14). O repositório é público.

## Decisão

**Autenticação**

- Login por email: modelo de usuário customizado desde a primeira migração, com `USERNAME_FIELD = 'email'` e email obrigatório e único para todos os perfis (detalhes no ADR 0018). A matrícula continua guardada, mas não serve para entrar.
- django-allauth 65.23.1 com verificação de email obrigatória. Redefinição de senha só pelo allauth, com os limites de `ACCOUNT_RATE_LIMITS` e `PASSWORD_RESET_TIMEOUT = 3600`. Sem django-ratelimit, django-axes ou pwned-passwords-django.
- Senhas com Argon2 (`argon2-cffi`), numa subclasse do hasher com cerca de 19 MiB de memória, `time_cost = 2` e `parallelism = 1`, para caber na instância de 2 GB (ADR 0015). Mínimo de 12 caracteres.
- MFA pelo allauth (TOTP com 10 códigos de recuperação, passkey opcional), **obrigatório para professor e administrador** por um middleware próprio, porque o allauth não obriga. O login do `/admin/` passa pelo mesmo fluxo (`admin.site.login = secure_admin_login(...)`). O administrador só redefine o MFA de alguém depois de confirmar a pessoa por outro canal, e isso é auditado. Aluno não tem 2FA na versão 1.
- Reautenticação para trocar email, desligar o MFA ou excluir a conta. Sessões encerradas quando a conta é recusada ou desativada.
- Sessões no banco. Cookies `Secure`, `HttpOnly` e `SameSite=Lax`. HSTS sem preload no início. `SECURE_PROXY_SSL_HEADER` configurado para o proxy (ADR 0019).
- CSP nativa do Django (`SECURE_CSP`, com nonce via `{% csp_nonce_attr %}`), começando em modo report-only: `default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; img-src 'self' data: blob:; worker-src 'self' blob:`. Isso exige ajustes no frontend, registrados na revisão do ADR 0013.
- Email transacional pelo Amazon SES, com SPF, DKIM e DMARC.

**Autorização (componente transversal do ADR 0011)**

- Três camadas:
  1. QuerySets com escopo `visiveis_para(user)` em todos os modelos, incluindo os filhos e as respostas parciais do HTMX.
  2. Funções de política puras (por exemplo, `pode_corrigir`).
  3. Mixins nas views.
- Objeto fora do escopo retorna 404; perfil sem permissão, 403 (testado pela matriz do ADR 0016).
- `visiveis_para(admin)` devolve `none()` para redações, e redações não são registradas no `/admin/` (RNF14).
- Formulários por perfil, com lista fechada de campos. Só o formulário do professor da turma tem o campo de nota.
- HTMX recebe 401 ou `HX-Redirect` quando a sessão expira; o token CSRF vai em `hx-headers`.
- Aluno nunca vê redações nem nomes dos colegas. O professor pode remover matrículas.

**Auditoria**

- Eventos: login e falha de login, mudanças de MFA, aprovação e recusa de professor, mudança de nota, acesso a PDF.

**PDFs**

- Guardados fora da pasta pública, com nomes UUID, servidos por uma view autenticada (`FileResponse`, ver ADR 0019).
- No envio: checagem da assinatura `%PDF-`, tamanho (até 10 MB) e número de páginas, depois sanitização com pikepdf 10.18.x num processo separado, sem rede, com tempo e memória limitados. A sanitização remove JavaScript, `OpenAction`, `AA`, arquivos embutidos, XFA e ações `Launch`, `SubmitForm`, `ImportData` e `URI`. Só a versão sanitizada é guardada.
- **Não rasterizar** os PDFs, para manter o texto selecionável (decisão do Edwu).
- PDF.js 6.5.438 servido pelo próprio sistema, com `enableScripting: false`, `isEvalSupported: false` e `enableXfa: false` (versão com a correção da CVE-2026-16633).
- Cabeçalhos da resposta: `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`, `Content-Security-Policy: sandbox` e nome de arquivo genérico.
- Sem ClamAV no início.
- Na exclusão, o arquivo é apagado com `transaction.on_commit(storage.delete)`.

**Menores e repositório público**

- O aluno menor usa o próprio email; o email do responsável não é coletado. Os termos indicam idade mínima de 12 anos.
- O repositório tem SECURITY.md, secret scanning e push protection ligados.

## Consequências

**Positivas**

- Cada falha grave do sistema antigo tem uma defesa específica e um teste correspondente (ADR 0016).
- O escopo por QuerySet torna o padrão seguro: esquecer um filtro devolve nada, não tudo.
- PDFs maliciosos perdem o conteúdo ativo antes de chegar a outro usuário.

**Negativas**

- O middleware que obriga o MFA e a subclasse do Argon2 são código próprio, que precisa de testes.
- A CSP estrita restringe como o Alpine.js e o HTMX podem ser usados (revisão do ADR 0013).
- A sanitização com pikepdf não cobre falhas do próprio leitor; o PDF.js precisa ser atualizado sempre que houver correção de segurança.
- O SES exige configuração de DNS e saída do sandbox antes de enviar emails a usuários reais.

## Pendências

- Avaliar o ECA Digital (Lei 15.211/2025) antes de abrir o sistema ao público.
- Divergência resolvida a favor do ADR 0019: o documento de autenticação propunha nginx com `X-Accel-Redirect`; o deploy usa Caddy com `FileResponse`.

## Como medir (fitness functions)

- A matriz de autorização do ADR 0016 cobre todas as views.
- `manage.py check --deploy` passa com as configurações de produção.
- Nenhum professor ou administrador ativo sem MFA (consulta periódica).
- Os relatórios da CSP em modo report-only ficam vazios antes de passar ao modo de bloqueio.

## Referências

- Documento de autenticação e autorização (com revisão): https://claude.ai/artifact/MEkCkE1ab67YokSNCAkoiJ
- django-allauth: https://docs.allauth.org/
- Django, Content Security Policy: https://docs.djangoproject.com/en/6.1/ref/csp/
- pikepdf: https://pikepdf.readthedocs.io/
- OWASP ASVS: https://owasp.org/www-project-application-security-verification-standard/

## Revisões

- 2026-12-12: pendência resolvida: o login é por email, para todos os perfis (decisão do Edwu).
- 2026-12-12: pendência do ECA Digital resolvida pelo ADR 0020. O aluno declara ter 12 anos ou mais ao aceitar os termos, a data de nascimento não é coletada e toda conta de aluno é tratada como de adolescente. A entrada do aluno na turma passa a depender de aprovação do professor da turma (decisão do Edwu), e o escopo `visiveis_para(aluno)` só considera a turma depois de aprovada. A auditoria ganha os eventos `aluno_turma_solicitada`, `aluno_turma_aprovada`, `aluno_turma_recusada` e `denuncia_registrada`.
- 2026-12-12: os limites de tentativas do allauth (`ACCOUNT_RATE_LIMITS`) usam o cache no próprio PostgreSQL (`DatabaseCache`, tabela `nucleo_cache` criada por migração), para valerem em todos os workers do gunicorn sem Redis (decisão do Edwu).
- 2026-12-12: no cadastro, matrícula ou SIAPE já usado é avisado com clareza ("Já existe uma conta com esta matrícula"), em vez de uma mensagem genérica, mesmo revelando que a matrícula está cadastrada (decisão do Edwu).
- 2026-12-13: decisões de implementação aprovadas pelo Edwu (ADR 0022): a passkey fica para depois (só TOTP e códigos de recuperação); professor e administrador não removem o TOTP, e códigos de recuperação sozinhos não contam como MFA ativo; antes de ativar o MFA, só sair, reautenticar, as telas do MFA, a página inicial, os termos e o `/healthz` ficam liberados; a sessão segue o padrão de 2 semanas do Django; a CSP report-only ainda não tem endpoint de relatórios; as sessões também são encerradas na exclusão de conta. Os riscos aceitos estão nas consequências do ADR 0022.
- 2026-12-13: detalhes dos PDFs aprovados pelo Edwu (ADR 0023): até 10 páginas; o processo de sanitização roda com `python -I -B`, sem Django, com ambiente vazio, socket desligado no Python (sem isolamento de rede pelo sistema), 20 s de relógio, 15 s de CPU, 768 MiB de memória e nenhum arquivo gravado; também saem as ações `GoToR`, `GoToE`, `RichMediaExecute`, `ResetForm`, `Rendition`, `Sound` e `Movie`, as anotações de anexo e mídia e os metadados do documento; PDF com senha de abertura é recusado; a assinatura `%PDF-` é exigida no byte 0; o PDF é servido como download com o nome `redacao.pdf` até o PDF.js chegar com a correção.
- 2026-12-13: no visualizador do PDF (ADR 0024), o PDF.js roda com `isEvalSupported: false` e `enableXfa: false`; `enableScripting` é opção do visualizador completo e não se aplica à biblioteca usada, que não executa scripts do PDF (o QuickJS nem é servido). As cores dos marcadores vêm de classes CSS, para não liberar `unsafe-inline`. O PDF com as marcações é desenhado num processo isolado igual ao do sanitizador (decisão do Edwu).
- 2026-12-13: o formulário público de denúncia aceita até 5 envios por hora por IP, com o limitador do allauth, e tem um campo-armadilha escondido contra robôs, sem CAPTCHA (decisão do Edwu, ADR 0026).
- 2026-12-16: o isolamento do sanitizador no deploy passa a ser um container separado, sem rede e sem volumes (ADR 0040), no lugar do socket desligado só no Python.
- 2026-12-25: a revisão de 12/12 sobre matrícula ou SIAPE repetido deixa de valer: a tela não avisa mais, e a explicação vai por email (ADR 0068, decisão do Edwu).
