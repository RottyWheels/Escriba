# ADR 0022: Decisões de implementação dos módulos de contas, turmas e atividades

- **Status:** Aceita
- **Data:** 2026-12-13
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0005, 0007, 0011, 0012, 0013, 0014, 0016, 0017, 0018, 0019, 0020, 0021
- **Revisada em parte por:** ADR 0030 (sessão, EXIF e código da turma)

## Contexto

Os módulos de contas, turmas e atividades foram implementados a partir dos ADRs 0011 a 0021. Pelo caminho, várias escolhas foram feitas no código sem estarem escritas em nenhum ADR: números (limites e tamanhos), regras de recusa, arquivamento e exclusão, quem vê o quê, telas, eventos de auditoria, infraestrutura e o design system. Um levantamento comparou o código com os ADRs e listou essas escolhas. O Edwu revisou a lista em 2026-12-13 e aprovou todas como estão implementadas, sem as alternativas sugeridas no levantamento.

## Decisão

As decisões abaixo valem como estão no código (decisão do Edwu, 2026-12-13).

**Atividades e textos motivadores** (`src/escriba/atividades/`)

- Confirmadas as decisões (a) a (i) registradas nas Revisões do ADR 0018:
  - administrador sem acesso a atividades e textos;
  - só o autor edita, e o professor atual da turma só lê;
  - depois do início, só prazo e textos mudam;
  - o aluno vê a atividade só a partir do início;
  - não há exclusão de atividade, e o texto só é excluído sem uso;
  - textos só do banco do próprio professor, e os de outro entram por cópia;
  - ordem pela posição digitada;
  - imagem com descrição obrigatória, até 5 MB, em `textos_motivadores/<uuid>`;
  - sem gancho de exclusão.
- O texto motivador tem no máximo 20.000 caracteres, o mesmo limite da redação.
- Tamanhos: título do texto com 150 caracteres, tema com 300, descrição da imagem com 500.
- A imagem é validada pelos primeiros bytes (PNG, JPEG ou WebP), sem recodificar. É servida com `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`, `Content-Disposition: inline` e nome genérico, sem `Content-Security-Policy: sandbox`.
- A cópia de um texto recebe o título "<título> (cópia)". Qualquer professor que vê o texto pode copiá-lo para o próprio banco.
- Apagar uma turma sem alunos apaga também o vínculo com as atividades. A atividade pode ficar sem turma.
- A turma arquivada continua mostrando as atividades ao aluno que está nela e ao professor atual.
- O aluno aprovado vê todas as atividades já iniciadas da turma, inclusive as anteriores à entrada dele.
- Rotas:
  - `/textos/` (lista, novo, detalhe, editar, duplicar, excluir, imagem);
  - `/atividades/` (lista, nova, detalhe, editar);
  - `/minhas-atividades/`.
- O menu do professor ganha "Atividades" e "Criar atividade" (RF11). O menu do aluno ganha "Atividades".
- `contas/servicos.py` exporta o `PoliticaMixin`, para que as views dos outros módulos usem só a interface pública de contas.

**Contas e turmas** (`src/escriba/contas/`)

- Aprovação de professores e administração de alunos em telas próprias:
  - `/administracao/professores/`;
  - `/administracao/alunos/`, com busca por nome, email ou matrícula e 50 por página;
  - troca de turma do aluno.

  O `/admin/` do Django fica só para consulta de usuários e turmas e para o cadastro de campus. `Group` sai do admin.
- O professor recusado tem a conta desativada, não apagada. O professor pendente entra no sistema, mas só vê o painel.
- O administrador é criado só pelo comando `criar_administrador`. A senha é pedida no terminal ou lida de `ESCRIBA_SENHA_ADMIN` com `--no-input`. O administrador não exclui a própria conta.
- Turmas:
  - o professor edita nome e campus;
  - turma arquivada não é editada e não recebe pedidos;
  - só turma sem nenhum aluno, nem pendente, pode ser excluída;
  - o código de entrada não muda;
  - o código usa um alfabeto sem O, 0, I e 1.
- Arquivar a turma recusa os pedidos pendentes (evento `aluno_turma_recusada`).
- A recusa e a remoção do aluno voltam `turma_id` para nulo. O aluno pendente não cancela nem troca o próprio pedido. Não há limite de tentativas para digitar o código da turma.
- O professor que exclui a conta é anonimizado ("Conta excluída", email `anonimo-<id>@anonimo.invalid`). As turmas ativas dele são arquivadas, e os emails e autenticadores do allauth são apagados.
- Escopo (`visiveis_para`):
  - o administrador vê todos os usuários e turmas;
  - o professor aprovado vê os alunos das turmas dele, inclusive os pendentes, com nome e matrícula;
  - o campus é visível ao administrador e ao professor aprovado.
- Cadastro:
  - matrícula ou SIAPE obrigatória;
  - declaração de 12 anos ou mais exigida só do aluno;
  - aceite dos termos obrigatório.

  Os termos estão na versão "2026-12", com texto provisório em `/termos/`.
- Tamanhos: nome do usuário com 150 caracteres, email com 254, matrícula com 20, nome do campus com 150 (único), nome da turma com 100, versão dos termos com 20.
- O email é guardado sempre em minúsculas, garantido por CHECK, e o UNIQUE do campo faz o papel de `UNIQUE (lower(email))`.

**Autenticação e segurança** (`src/escriba/config/settings/`, `src/escriba/contas/`)

- A passkey fica para depois. O MFA é só TOTP mais 10 códigos de recuperação.
- Professor e administrador não removem o próprio TOTP, e os códigos de recuperação sozinhos não contam como MFA ativo.
- Antes de ativar o MFA, ficam liberadas só estas rotas:
  - sair;
  - reautenticar;
  - telas do MFA;
  - página inicial;
  - termos;
  - `/healthz`.
- Os limites de tentativas e a verificação de email seguem os padrões do allauth (link válido por 3 dias). A sessão segue o padrão do Django: 2 semanas, sem expirar ao fechar o navegador.
- Senha com 12 caracteres ou mais, validada contra semelhança com os dados do usuário, senhas comuns e senhas só numéricas. O usuário pode trocar o email.
- Cabeçalhos:
  - `X-Frame-Options: DENY`;
  - `Referrer-Policy: same-origin`;
  - HSTS de 1 ano sem `includeSubDomains`, configurável.
- Em produção:
  - `SECRET_KEY` com 50 caracteres ou mais;
  - redirect para HTTPS, exceto `/healthz`;
  - `CONN_MAX_AGE` de 60;
  - SES em `sa-east-1`, porta 587, timeout de 10 s.
- A CSP report-only não tem endpoint de relatórios.
- As sessões são encerradas também na exclusão de conta.
- O catálogo `/design/` é público e só existe com `DEBUG` ligado.
- Fuso `America/Bahia`, idioma `pt-br`.

**Auditoria** (`src/escriba/nucleo/models.py`, `src/escriba/contas/sinais.py`)

- Eventos novos:
  - `administrador_criado`;
  - `aluno_turma_removida`;
  - `conta_excluida`;
  - `mfa_falhou`;
  - `mfa_codigos_regenerados`;
  - `atividade_prazo_alterado`.
- O `login_falhou` guarda só o id da conta tentada, quando ela existe, e nunca o email digitado.
- A redefinição do MFA de alguém pelo `/admin/` é gravada como `mfa_desativado`, com o administrador como ator.

**Infraestrutura, CI e repositório**

- Imagens Docker de Python e PostgreSQL fixadas por digest.
- uv 0.11.32 instalado pelo pip, e usuário `escriba` (uid 1000) na imagem.
- Compose de desenvolvimento:
  - porta só em `127.0.0.1:8000`;
  - banco sem porta publicada;
  - `migrate` ao subir.
- Healthcheck da imagem a cada 30 s, timeout de 5 s, 3 tentativas. Gunicorn com log de acesso.
- CI com os jobs `check`, `frontend`, `segredos` e `imagem`, usando `check --deploy --fail-level WARNING`, timeouts de 10 a 15 minutos, cancelamento de execuções repetidas e artefato do CSS por 7 dias.
- Ainda não existem os jobs de E2E e Vitest nem a publicação no GHCR e o deploy.
- Dependabot semanal também para Docker e docker-compose. Ele ignora versão major do PostgreSQL (ADR 0014) e versões major e minor do Python (ADR 0016).
- pre-commit com ruff, `check-merge-conflict`, ajustes de fim de linha e espaços, e limite de 1 MB por arquivo.
- Tailwind v4.3.5 baixado e conferido por SHA-256 (`scripts/tailwind.py`). O CSS gerado não é versionado.
- O ADR 0021 vale como está escrito.

**Design system** (`src/escriba/static_src/css/app.css`, `src/escriba/templates/componentes/`)

- Direção visual "papiro e tinta", com paleta própria e contrastes WCAG anotados nos tokens.
- Fontes Literata (texto) e Atkinson Hyperlegible Next (interface), servidas pelo próprio servidor, sob a licença SIL OFL 1.1.
- Componentes de template: aviso, botão, campo, etiqueta, ícone e cartão de redação.
- Logo (íbis), favicon e o nome Escriba no cabeçalho.

## Consequências

**Positivas**

- O que está no código passa a estar escrito: cada escolha tem dono, data e lugar para ser revista.
- As regras de acesso de cada perfil e os eventos de auditoria ficam documentados para os testes e para a avaliação de riscos (ADR 0020).

**Riscos aceitos de propósito**

- **Imagem com EXIF:** as imagens dos textos motivadores podem guardar metadados, inclusive localização por GPS, porque não são recodificadas. São enviadas por professores, não por alunos.
- **Imagem sem sandbox:** a resposta da imagem não leva `Content-Security-Policy: sandbox`. O tipo é conferido pelos bytes e o `nosniff` impede outra interpretação.
- **Código da turma sem limite de tentativas:** um aluno logado pode tentar códigos à vontade. O espaço é de 32⁸ combinações, e a entrada ainda depende da aprovação do professor.
- **Sessão de 2 semanas:** num computador compartilhado, como os laboratórios da escola, quem não clicar em "Sair" continua logado.
- **CSP sem destino:** os relatórios da CSP em modo report-only não chegam a lugar nenhum. Antes de passar ao modo de bloqueio, será preciso um endpoint ou outra forma de colher as violações (ADR 0017).

**Fica para depois**

- Passkey (ADR 0017).
- Email ao professor quando o cadastro for aprovado ou recusado.
- Termos de uso e política de privacidade definitivos.
- Canal de denúncia, com a tabela `nucleo_denuncia` e o evento `denuncia_registrada` (ADR 0020).
- Página pública com o resumo da avaliação de riscos (ADR 0020).

## Como medir (fitness functions)

- A matriz de autorização (ADR 0016) cobre todas as rotas citadas aqui.
- Os testes de restrições, serviços e exclusão de conta continuam verdes.
- Cada risco aceito é revisto antes do primeiro usuário real.

## Referências

- Levantamento das decisões fora dos ADRs, revisado pelo Edwu em 2026-12-13 (conversa do projeto).
- ADR 0018, seção Revisões (decisões do módulo de atividades).
