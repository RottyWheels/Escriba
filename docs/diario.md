# Diário do projeto

Este diário conta a história da reformulação do Escriba (antes RedaWrite): o que foi
feito, quando, por quê, o que foi revisado e o que deu errado. As decisões em si ficam
nos [ADRs](adr/README.md); o que foi entregue em cada merge fica no
[CHANGELOG](../CHANGELOG.md).

Os horários estão no fuso de Brasília. Boa parte das análises, dos documentos e do código
foi produzida com apoio de um assistente de IA (Claude) e revisada pelo autor, que tomou
todas as decisões registradas aqui.

**Regra de manutenção:** a cada branch nova mesclada na `main`, este diário e o
`CHANGELOG.md` são atualizados.

## Contexto

O RedaWrite foi o TCC do curso no IFBA, apresentado em artigo de 2023: uma plataforma em
que o professor cria atividades de redação, o aluno envia o texto e o professor corrige
com marcadores coloridos e notas. O TCC já foi entregue; esta reformulação é um projeto
pessoal, sem prazo.

## 11/12/2026 — Análise do sistema antigo e requisitos

- **00h52.** Análise completa da proposta do artigo contra o que o código antigo (Django
  4.2, Bootstrap 4, jQuery, SQLite) fazia de fato. O núcleo do artigo estava implementado,
  mas com divergências de regra (o prazo só valia na interface; um reenvio apagava a
  correção) e falhas graves de segurança: quase nenhuma view checava o dono do recurso,
  um aluno conseguia alterar a própria nota por POST, havia XSS armazenado nas marcações,
  e o banco e a chave secreta estavam versionados. Não havia testes.
- **01h02.** Decisão: **reconstruir do zero**, tirando os requisitos do artigo e não do
  código. Saiu o documento de requisitos (RF01–RF29, RNF01–RNF11, RN01–RN14, RS01–RS08),
  cada item ligado ao trecho do artigo, com 9 perguntas em aberto.

## 12/12/2026 — Arquitetura, esqueleto e primeiros módulos

### Manhã: requisitos fechados e características arquiteturais

- **09h17.** Respostas às três perguntas que mudavam o projeto: o sistema **começa vazio**
  (sem migrar o banco antigo); quem se cadastra como professor **precisa ser aprovado pelo
  administrador**; o professor cria as turmas e o aluno escolhe em qual entrar (regra
  alterada mais tarde, ver ECA Digital e módulo de contas).
- **09h20.** Top 10 de características arquiteturais. **Revisão (09h35):** privacidade
  (LGPD) entrou, porque há alunos menores de idade; portabilidade saiu; usabilidade passou
  a incluir acessibilidade, porque os marcadores antigos dependiam só da cor. Entraram nos
  requisitos o RNF12 (WCAG 2.1 AA) e o RNF13 (LGPD).
- **09h57.** ADRs 0001 a 0010 (uma característica por ADR) e o índice, um commit por ADR
  no padrão `doc: ...`. Primeiro push para o GitHub logo depois.
- **10h05.** Comparação de estilos (monólito modular, camadas, baseada em serviços).
  Decisão: **monólito modular** com quatro módulos por domínio (ADR 0011).
- **10h28.** Backend: Django, Spring Boot com Spring Modulith, ASP.NET Core, Laravel,
  NestJS e, a pedido, Ruby on Rails. Decisão: **Django** (ADR 0012). Entrou nos requisitos
  a correção de redações em PDF (RF31–RF33, RNF14), com PDF.js no navegador.
- **11h01.** Frontend: a primeira recomendação foi Bootstrap 5, trocada por **Tailwind
  CSS 4** para ter liberdade visual. Decisão: templates do Django com HTMX, Alpine.js,
  PDF.js e Tailwind 4 (ADR 0013).
- **11h47.** Confirmado que não há prazo: o Django fica na 6.1 e passa para a 6.2 LTS
  (abril de 2027). As perguntas abertas dos requisitos foram fechadas com as suposições
  propostas, o que trouxe o banco pessoal de textos motivadores (RF34).
- **11h50.** **PostgreSQL 18** em todos os ambientes (ADR 0014). O 19 tinha acabado de sair.
- **12h28.** Hospedagem: a recomendação inicial foi uma VPS da Hostinger; por interesse em
  aprender AWS, a decisão foi o **Amazon Lightsail em São Paulo**, começando pelo plano
  gratuito da AWS, só com dados de teste (ADR 0015).

### Tarde: análises em paralelo e revisões

- **12h30.** Quatro análises em paralelo: testes e CI, autenticação e autorização, modelo
  de dados, estrutura do repositório e deploy.
- **12h40.** **Revisão crítica de cada análise com um modelo mais forte.** Achados: três
  erros quebrariam o CI na primeira execução; o deploy como escrito não funcionaria, e o
  GitHub Free não dá aprovação manual de deploy em repositório privado; a CSP proposta
  quebrava o Alpine.js comum (exige o build `@alpinejs/csp`); o administrador teria acesso
  a todas as redações, contra o RNF14; o modelo de dados podia cair de 16 para 12 tabelas.
- **12h42.** Decisões: **não rasterizar PDFs** (o texto precisa ser selecionável), então
  o PDF é sanitizado no envio; **MFA obrigatório para professor** e administrador; aluno
  menor usa o **próprio email**; **repositório público**. Licença **MIT**.
- **13h01.** LICENSE e ADRs 0016 (testes e CI), 0017 (autenticação e autorização),
  0018 (modelo de dados) e 0019 (repositório e deploy); revisão de CSP no ADR 0013.
- **Problema:** o push desses commits foi feito antes de uma correção local no LICENSE, e
  as duas versões se juntaram num merge (13h11). Por isso os ADRs 0016 a 0019 aparecem
  duplicados no histórico. O conteúdo final ficou correto e o histórico não foi reescrito.
- **13h14.** Decisões: login por email, Python 3.13, imagem de deploy pública. Os ADRs
  0003, 0004, 0010 e 0011 deixaram de citar o prazo do TCC.
- **13h16.** Sete regras do modelo de dados decididas e registradas no ADR 0018: exclusão
  de conta seguindo a LGPD, texto motivador só leitura depois que uma atividade que o usa
  começa, prazo alterável com auditoria, autoria preservada na troca de professor, envio
  novo de PDF substitui o anterior, matrícula única, troca de turma no escopo.
- **13h17 a 14h13.** **Avaliação do ECA Digital** (Lei 15.211/2025, sem valor de parecer
  jurídico). Conclusão: aplica-se de forma proporcional. Toda conta de aluno passa a ser
  tratada como de adolescente; **o professor aprova a entrada do aluno na turma**; canal
  de denúncia; avaliação de riscos pública. Registrado no ADR 0020, com revisões nos ADRs
  0005, 0006, 0007, 0017 e 0018 e novos requisitos (RNF15 e outros).

### Tarde: esqueleto e Docker

- **14h35.** Esqueleto do projeto em 11 commits: uv, Python 3.13, settings por ambiente,
  módulos com contratos do import-linter, usuário com login por email, template base
  acessível, build do Tailwind sem Node, Docker Compose com PostgreSQL 18, pre-commit com
  gitleaks, CI no GitHub Actions e Dependabot. 30 testes, 94% de cobertura.
- **14h42.** Como não havia uv nem Python 3.13 na máquina de desenvolvimento, **a aplicação
  inteira passou a rodar no Docker** (Dockerfile com alvos de desenvolvimento e produção).
- **Problema (14h47):** no Windows o PostgreSQL não conseguiu usar a porta 5432. O compose
  deixou de publicar a porta do banco. **14h51:** o sistema rodou no Docker local.
- **14h52.** Decisão: focar na estrutura e na funcionalidade; a identidade visual fica para
  depois. O desenvolvimento passou a rodar direto na máquina local, para usar o Docker de
  lá e ver os erros na hora.

### Fim da tarde: design system, contas e o nome Escriba

- **15h05 a 15h31.** Design system: direção "papiro e tinta", inspirada no Egito antigo e
  em Thoth, sem caricatura; fontes Atkinson Hyperlegible Next e Literata; marcadores pelas
  5 competências do ENEM, cada uma com cor e estilo de sublinhado próprios. **Nome do
  produto: Escriba.** Logo: cabeça de íbis dentro do disco com a lua crescente.
- **15h00 a 15h31.** Módulo de contas e turmas em 10 commits: cadastro, login por email com
  MFA obrigatório (django-allauth), aprovação de professor, turmas, pedido de entrada
  aprovado pelo professor, exclusão de conta pela LGPD, trilha de auditoria imutável e
  matriz de autorização perfil × view. 291 testes, 98% de cobertura. **Desvio:** em vez de
  escolher numa lista, o aluno entra na turma com um código de 8 caracteres, para não
  expor as turmas dos outros.
- **15h50.** Criada a branch `feature/modulos`. **Revisão do código** e troca do nome
  RedaWrite → Escriba em todo o projeto, inclusive no pacote Python (ADR 0021). A revisão
  achou uma falha: o middleware do MFA aceitava só códigos de recuperação sem exigir o
  TOTP. 294 testes.
- **16h26.** Decisões: limite de tentativas de login com cache no PostgreSQL; aviso claro
  de matrícula já cadastrada; entrada por código mais aprovação do professor. 295 testes.
- **16h40.** **PR #1 mesclado:** tudo desde o esqueleto até o nome Escriba (35 commits,
  131 arquivos). Em seguida entraram dois PRs do Dependabot: o #2 (uv-build) e o #3
  (PostgreSQL 18 → 19 no compose de desenvolvimento).

### Noite: atividades, decisões fora dos ADRs e o PR errado

- **17h07.** Módulo de atividades em 6 commits na `feature/modulos`: banco pessoal de
  textos motivadores, imagens validadas pelos bytes e guardadas fora da pasta pública,
  atividades com prazo auditado, telas do professor e do aluno, 12 rotas novas na matriz
  de autorização. 469 testes, 98% de cobertura. Foi feito numa worktree separada, porque
  a pasta principal tinha voltado para a `main`.
- **21h22.** **Nova regra:** toda decisão que não esteja coberta pelos ADRs precisa ser
  revisada pelo autor e registrada em ADR. O levantamento encontrou **64 escolhas** fora
  dos ADRs nos módulos de contas, turmas e atividades, agora em revisão. As mais
  importantes: telas próprias de administração em vez do `/admin/` (diverge do ADR 0012),
  sessão de 2 semanas, limite de tentativas do código da turma, tratamento de EXIF das
  imagens, passkey adiada e CSP sem endpoint de relatório.
- **Problema (21h30):** o CSS gerado pelo Tailwind aparecia como arquivo novo na `main`,
  porque o `.gitignore` ainda usava o caminho antigo `redawrite`. Resolvido com o merge
  da `feature/modulos`.
- **21h44.** Push da `feature/modulos` com o módulo de atividades. O repositório no GitHub
  passou a se chamar `RottyWheels/Escriba`.
- **21h48.** Branch `fix/postgres-18`: o PR #3 do Dependabot tinha levado o compose de
  desenvolvimento para o PostgreSQL 19, contra o ADR 0014 (o 19 não abre o volume do 18
  sem `pg_upgrade`, e o CI continua no 18). A correção volta para o 18 e faz o Dependabot
  ignorar versões major do PostgreSQL e major/minor do Python.
- **Problema (21h59): o PR #4 foi aberto a partir da branch errada.** Ele levou o módulo de
  atividades inteiro para a `main` com o título da correção do PostgreSQL. O conteúdo
  estava certo e o CI passou, mas a mensagem do commit não batia com o que ele trazia, e a
  correção do PostgreSQL não tinha entrado.
- **22h01.** Escolha: **reescrever a `main`**. Ela voltou para o commit anterior ao PR #4
  com `git push --force-with-lease`, sem perder nada, porque o conteúdo era o mesmo da
  `feature/modulos`. O PR #4 continua aparecendo como mesclado no GitHub, mas o commit
  dele não está mais na `main`. Lição: antes de criar um PR, conferir a branch em
  "compare" e o número de arquivos.
- **22h02.** **PR #5 mesclado:** PostgreSQL de volta ao 18 e Dependabot sem versões major.
- **22h05.** **PR #6 mesclado:** módulo de atividades.
- **22h14.** Criados este diário e o `CHANGELOG.md`.
- **22h25.** O Edwu revisou as escolhas feitas fora dos ADRs e **aprovou todas como estão
  implementadas**. Elas viraram o **ADR 0022** (decisões de implementação de contas, turmas
  e atividades), com os riscos aceitos de propósito (EXIF nas imagens, imagem sem sandbox,
  código da turma sem limite de tentativas, sessão de 2 semanas, CSP sem endpoint) e o que
  fica para depois. Os ADRs 0007, 0012, 0013, 0017, 0018 e 0021 ganharam linhas de
  revisão apontando para ele. Branch `doc/decisoes-implementacao`.
- **22h38.** Limpeza: as três worktrees extras saíram, e a pasta principal voltou a ser o
  único lugar de trabalho, na `main` atualizada.
- **22h41.** Branch `feature/redacoes`: módulo de redações em 6 commits. O aluno envia em
  texto ou PDF e edita dentro do prazo; o professor lista as redações das turmas dele. O PDF
  é limpo pelo pikepdf num processo separado, sem rasterizar. Um gatilho congela o
  conteúdo quando a correção começa (RS02). Abrir a redação e baixar o PDF ficam na
  auditoria, e a exclusão do aluno apaga as redações e os PDFs. A lista de atividades do
  aluno passou para o módulo de redações. 616 testes, 97,5% de cobertura.
- **23h19.** O Edwu aprovou as 33 decisões do módulo que não estavam nos ADRs. Elas viraram
  o **ADR 0023**, com revisões nos ADRs 0007, 0011, 0017 e 0018. Risco registrado: a
  correção pode começar antes do fim do prazo (diverge da RN10), a tratar no módulo de
  correção.

## 13/12/2026 — Módulo de correção

- **Madrugada.** Branch `feature/correcao`: módulo de correção em 5 commits. O professor
  marca trechos do texto (com a repetição marcando todas as ocorrências da palavra) ou
  áreas do PDF, que agora aparece no navegador pelo PDF.js 6.5.438, baixado e conferido
  pelo SHA-512. Dá as cinco notas com a soma ao vivo, salva rascunho, conclui e reabre. O
  aluno só vê o resultado depois de concluído e, numa redação em PDF, baixa o PDF com as
  áreas desenhadas. Cada tipo de marcador tem cor, estilo e selo próprios, para não
  depender só da cor. O Vitest entrou no CI para as funções puras de JavaScript. 784
  testes no pytest (97% de cobertura) e 15 no Vitest.
- **01h47.** O Edwu aprovou as 16 decisões do módulo que não estavam nos ADRs. Elas viraram
  o **ADR 0024**, com revisões nos ADRs 0007, 0011, 0013, 0016, 0017 e 0018. Ficam
  pendentes o E2E com Playwright e axe-core e a correção antes do fim do prazo (RN10).
- **03h54.** O Edwu decidiu que a correção só começa depois do prazo da atividade (RN10).
  Antes do prazo, o professor vê a redação, mas a tela de correção e as ações dão 403 com
  a explicação; o aluno edita até o fim. Revisões nos ADRs 0023 e 0024. De quebra, saiu o
  botão de correção que aparecia duplicado na página da redação. 818 testes.
- **04h21.** O Edwu perguntou se as mensagens de erro saem do backend e são só mostradas
  pelo frontend. Não saíam assim: eram textos em português espalhados pelo código, sem
  gettext, sem catálogo e sem código de erro, e duas frases eram montadas no JavaScript.
  Ele escolheu o i18n completo do Django. Às 04h24 pediu uma pausa para mesclar a
  `feature/correcao`, e às 04h28 mandou continuar.
- **05h12.** Branch `feature/i18n`. Os 64 erros de regra ganharam um código estável, que os
  testes conferem no lugar do texto. As mensagens, os rótulos e os nomes dos modelos passam
  pelo gettext, e os templates usam `{% translate %}`. O JavaScript recebe as frases do
  servidor em `data-*`. O catálogo `.po` do português tem 495 textos, o CI confere se ele
  está em dia, e a imagem de produção leva o `.mo` compilado. Testes de varredura barram
  erro sem código, texto sem gettext, texto solto nos templates e frase escrita no
  JavaScript. Ficou registrado no **ADR 0025**, com revisões nos ADRs 0004 e 0013. 874
  testes no pytest e 17 no Vitest.
- **05h17.** O Edwu aprovou as 15 decisões de implementação do i18n e as 3 da regra do
  prazo que estavam pendentes (prazo estendido, página 403 e "ver como o aluno vê").
  Viraram revisões nos ADRs 0025, 0016 e 0024.
- **05h28.** Branch `feature/denuncia`: canal de denúncia e contato (ADR 0020, RF36). O
  formulário é público, então um responsável sem conta também pode denunciar ou pedir acesso
  aos dados e a exclusão da conta. Cada envio recebe um protocolo, e há uma armadilha para
  robôs e um limite de 5 envios por hora por IP. Na tela do resultado, o aluno denuncia a
  correção com um clique, e uma cópia dos comentários vai junto. O administrador trata a
  fila e responde, e a resposta vai por email. Registro e resposta entram na auditoria.
  Também entraram as páginas públicas de termos, privacidade e segurança e riscos, e o
  rascunho da avaliação de riscos em `docs/avaliacao-de-riscos.md`, todos para o Edwu
  revisar. 973 testes no pytest e 17 no Vitest.
- **05h52.** O Edwu aprovou as 12 decisões do canal de denúncia como estão. Elas viraram o ADR 0026,
  com revisões nos ADRs 0007, 0011, 0017, 0018 e 0020. Os prazos de retenção e de resposta
  das denúncias continuam em aberto, e os textos legais seguem como rascunho.
- **06h15.** Branch `doc/pendencias-denuncia-readme`. O Edwu fechou as pendências do ADR 0026:
  resposta em até 15 dias (LGPD, art. 19), denúncias guardadas por 5 anos depois de
  respondidas, auditoria por no mínimo 6 meses (Marco Civil, art. 15) e ele mesmo como
  controlador dos dados enquanto o Escriba for projeto pessoal. As páginas de privacidade,
  termos e segurança e a avaliação de riscos passaram a dizer isso, ainda como rascunho. A
  exclusão das denúncias vencidas, a limpeza da auditoria e o destaque das denúncias perto
  do prazo ficam como pendência de implementação. O README foi atualizado para o estado
  atual do projeto.
- **07h06.** Branch `feature/e2e`: os cinco testes ponta a ponta do ADR 0016, com Playwright
  1.66.0, Chromium headless e axe-core 4.14.1 (WCAG 2.1 A e AA) em cada tela principal,
  e TOTP real gerado a partir do segredo. Cobrem o cadastro e a aprovação do professor com
  MFA; a turma, a entrada do aluno, a atividade e o envio em texto e PDF; a correção do
  texto só pelo teclado e do PDF pelo PDF.js, com o resultado do aluno; o acesso negado
  pela interface; e as páginas públicas com a denúncia sem conta. Rodam num serviço
  próprio do compose (perfil `e2e`) e num job novo do CI. O axe não achou violações, mas
  a árvore de acessibilidade mostrou dois problemas, corrigidos à parte: o rótulo
  "Comentário geral" apontava para o campo do marcador (ids repetidos), e o 404 era a
  página do Django, em inglês. 976 testes no pytest, 17 no Vitest e 5 no E2E.
- **07h07.** O Edwu aprovou as 14 decisões dos testes E2E como estão. Elas viraram o ADR 0027,
  com uma revisão no ADR 0016. Ficam pendentes a verificação manual com o NVDA e as frases do
  allauth em inglês.
- **08h44.** Branch `feature/retencao-denuncias`: as pendências de implementação do ADR 0026.
  O comando `excluir_denuncias_vencidas` apaga as denúncias respondidas há mais de 5 anos. O
  `expurgar_auditoria` apaga da trilha os registros de acesso com mais de 1 ano e os demais
  eventos com mais de 5 anos. A trilha continua imutável: o gatilho só aceita o DELETE feito
  pelo expurgo, com uma marca ligada na transação, e só de eventos com mais de 183 dias;
  UPDATE segue recusado. Os dois comandos têm `--dry-run`, podem rodar de novo sem efeito e
  registram na auditoria só a quantidade. A fila do administrador passou a ordenar pelo
  prazo de 15 dias e a mostrar, em texto e com ícone, "Vence em N dias" a partir do 10º dia
  e "Vencido há N dias" depois. Agendar os comandos fica para o deploy. 993 testes no
  pytest, 17 no Vitest e 5 no E2E. As decisões fora dos ADRs foram para a revisão do Edwu.
- **08h47.** O Edwu aprovou as 10 decisões da retenção como estão. Elas viraram o ADR 0028,
  com revisões nos ADRs 0018 e 0026.
- **09h03.** Branch `feature/identidade-visual`, a partir da `main`: o design system "papiro e
  tinta" passa a valer em todas as telas, que até aqui tinham HTML semântico e Tailwind mínimo.
  Entraram o cabeçalho com a assinatura do Escriba e um friso de pigmentos, a navegação com a
  página atual marcada (`aria-current` e sublinhado grosso), as mensagens com o visual de
  aviso, o rodapé, e padrões novos no `app.css` (topo de página, ficha, tabela, lista de
  itens, grade de cartões, filtros, paginação, texto corrido e abertura). As telas do allauth
  ganharam o visual dos campos e botões. Os marcadores continuam pelos tipos de erro (ADR
  0018), não pelas competências. Nenhum texto mudou. O axe não achou violações em 27 telas,
  inclusive no celular. 977 testes no pytest, 17 no Vitest e 5 no E2E. As escolhas fora dos
  ADRs foram listadas para o Edwu revisar.
- **09h05.** O Edwu aprovou as 13 decisões da identidade visual como estão. Elas viraram o
  ADR 0029 (o 0028 é o da retenção), com uma revisão
  no ADR 0013.

## 14/12/2026 — Ajustes da identidade visual

- **23h58.** Branch `fix/cadastro-radios`. Na tela de cadastro do allauth, os rádios de
  aluno e professor, as caixas de seleção e as regras de senha estavam desalinhados: o
  navegador fecha o `<p>` do `form.as_p` antes de `<div>` e `<ul>`, e o CSS anterior não
  previa isso. Agora os rádios ficam como opções de 44px, as caixas de seleção ficam ao lado
  do rótulo com a dica embaixo, e as regras de senha viram uma lista pequena. O axe segue
  sem violações.
  
## 15/12/2026 — Tela de denúncias com erro no Docker local

- **00h07.** O Edwu relatou que a tela de denúncias do administrador não funcionava. O log
  do `web` mostrava erro 500 com `relation "nucleo_denuncia" does not exist`. A causa não
  era o código: o contêiner tinha subido em 12/12, antes do pull dos merges das denúncias e
  da retenção, e o compose só roda o `migrate` na subida. O `runserver` recarregou o código
  novo, mas as migrações `denuncias.0001`, `nucleo.0007` e `nucleo.0008` ficaram pendentes.
  Aplicadas com `docker compose exec web python manage.py migrate` (só esquema, sem apagar
  dados), a tela voltou a responder 200. Branch `fix/migracoes-pendentes-dev`: o README
  ganhou a seção "Depois de um `git pull`".
- **00h30.** A pedido do Edwu, para testar à mão sem cadastrar tudo, saiu o comando
  `popular_dev` (branch `feature/popular-dev`): 6 alunos fictícios aprovados na turma, 3
  textos motivadores, uma atividade com prazo de 7 dias e 6 redações com erros propositais.
  Ele usa os serviços dos módulos, recusa rodar sem `DEBUG` e não duplica nada se rodar de
  novo. 998 testes no pytest.

- **01h33.** O Edwu pediu para aplicar tudo o que faltava, menos o deploy. Branch
  `fix/allauth-em-ingles`: a única frase do allauth que aparecia em inglês era o "sign in" da
  tela de cadastro. A tradução certa entrou no catálogo do projeto, que vale sobre o do
  allauth. Como o `.mo` não vai para o Git, o compose passou a compilar o catálogo quando o
  `web` sobe.

- **01h46.** Branch `feat/cadastro-por-perfil`: fecha os dois desvios dos requisitos. O
  cadastro começa pela escolha do perfil (RF01), e o formulário já vem como de aluno ou de
  professor, com o rótulo certo (matrícula ou SIAPE) e a declaração de idade só para o aluno.
  O login leva à página de atividades do perfil (RF04); administrador, professor pendente e
  aluno sem turma aprovada continuam indo para o painel. No documento de requisitos, o RF02
  e o RF03 passaram a descrever o cadastro com código da turma e o login por email. 1008
  testes no pytest e 5 no E2E.

- **01h50.** Branch `feat/email-decisao-do-professor`: o professor passa a receber um email
  quando o administrador aprova ou recusa o cadastro (pendência do ADR 0022). O envio
  acontece depois de a decisão ser gravada; se falhar, fica no log, só com o id. 1011 testes.

- **02h02.** Branch `feat/pedidos-de-dados`: o administrador passa a conseguir atender os
  pedidos de acesso e de exclusão de dados do RF36, que até aqui só podiam ser recebidos.
  Depois de reautenticar, ele procura a conta pelo email ou pela matrícula, baixa um ZIP com
  os dados (JSON, PDFs e imagens) ou exclui a conta digitando o email dela. A exportação
  entrou na auditoria (migração `nucleo.0009`). Antes de excluir, o contato é copiado para as
  denúncias ainda sem resposta, para a resposta chegar. 1044 testes no pytest e 5 no E2E.

- **02h17.** Branch `feat/csp-bloqueio`: a CSP deixou de só avisar e passou a bloquear, com a
  mesma política do ADR 0017. Como não há endpoint de relatórios, as violações são colhidas
  nos E2E: a vigia falha o teste se o navegador barrar qualquer coisa, e um teste novo passa
  pelo `/admin/` e pelas telas de conta. Nenhuma violação nas telas. O axe passou a ser
  injetado pelo protocolo do navegador, porque a CSP barra o `<script>` inline. 1044 testes
  no pytest e 7 no E2E.

- **02h29.** Branch `doc/textos-legais-e-riscos`: rascunhos de termos, privacidade, página de
  riscos e avaliação de riscos atualizados. Entraram as bases legais, os direitos da LGPD, os
  logs com endereço IP, o atendimento a pedidos de dados e os riscos R10 a R12. A privacidade
  dizia que o administrador não vê redações, o que deixou de valer na cópia de um pedido de
  acesso. A revisão dos riscos aceitos está em `docs/revisao-dos-riscos-aceitos.md`; na
  revisão apareceu que a sessão só dura 2 semanas com "Lembrar de Mim" marcado. Nada disso
  está aprovado ainda.

- **03h05.** O Edwu aprovou as recomendações da revisão dos riscos e a correção de dados
  (branch `fix/riscos-aceitos`, ADR 0030). A sessão passou a durar no máximo 12 horas e a
  acabar ao fechar o navegador, sem "Lembrar de Mim". A imagem do texto motivador é regravada
  no envio com o Pillow, sem EXIF e com a orientação aplicada. O código da turma aceita 10
  tentativas por hora por aluno. O administrador corrige nome e matrícula na tela do
  atendimento (novo evento `dados_corrigidos`, que guarda só os campos). Os testes que
  mandavam bytes falsos de PNG passaram a usar imagens de verdade (`tests/imagens.py`).
  1065 testes no pytest.
- **03h11.** ADR 0031 (branch `doc/adr-0031`): registra as escolhas do atendimento a pedidos
  de dados, do cadastro por perfil, do email ao professor e da CSP, aprovadas pelo Edwu.

## 15/12/2026 — Menu flutuante de marcadores (noite)

- **23h30.** O Edwu pediu de volta o menu do sistema antigo, que aparecia junto do texto
  selecionado. Partimos da `main`, porque as dez branches empilhadas já estavam mescladas
  (até o PR #21), e criamos `feat/menu-na-selecao`. O menu mostra um botão por tipo e um
  comentário opcional; escolher o tipo envia o formulário "Novo marcador", que continua
  valendo sem JavaScript. Funciona também depois de arrastar a área no PDF. Teclado: Alt+M
  entra no menu, setas trocam de botão e Esc fecha. As escolhas estão no ADR 0032, que fica
  como proposta até o Edwu revisar. A função de posição tem testes no vitest; faltam rodar
  o pytest e o E2E (o computador do Edwu não tem Postgres fora do Docker) e a verificação
  com o NVDA.

## 16/12/2026 — Menu de marcadores só com as siglas (manhã)

- **08h48.** Depois de testar o menu, o Edwu pediu que os botões mostrassem só a abreviação
  e que a legenda ficasse em outra parte da tela. Os botões ficaram com a sigla e a correção
  (texto e PDF) ganhou a "Legenda dos marcadores" acima de "Novo marcador". A primeira versão
  tinha só o nome do tipo no `aria-label` e o axe reprovou (WCAG 2.5.3, o texto visível
  precisa estar no nome acessível); o nome ficou "GRA: Gramática". ADR 0032 atualizado.

- **09h08.** O Edwu pediu também o comentário ao passar o mouse sobre a palavra marcada. A
  dica vale na correção e no resultado do aluno, abre com mouse, foco ou toque e fecha com
  Esc. O E2E confere também que a seleção dentro e depois de um trecho marcado continua
  dando as posições certas.

- **10h17.** Com o menu funcionando, o Edwu achou o cartão "Novo marcador" desnecessário. O
  formulário foi para um `<details>` fechado, porque o menu o envia e ele é o caminho sem
  JavaScript e sem seleção, e a lista de marcadores subiu para a coluna, abaixo da legenda.

- **11h56.** O Edwu preferiu remover o formulário de marcador de vez. O menu virou o próprio
  formulário e, para não tirar o caminho por teclado, a redação e as páginas do PDF passaram a
  receber o foco: setas escolhem a palavra ou movem a área, Enter abre o menu. Marcar agora
  exige JavaScript, o que revê essa parte do ADR 0016. Suíte inteira e E2E passando.

- **11h58.** O Edwu revisou e aprovou o ADR 0032, inclusive o atalho Alt+M, o menu abrir ao
  fim da seleção e a posição abaixo do trecho no toque.

## 16/12/2026 — Responsividade (tarde)

- **12h07.** Revisão das telas em 360, 768 e 1280 px (branch `fix/responsividade`). No desktop
  nada quebrado. No celular: texto motivador com link longo vazava 239 px, o filtro das
  redações recebidas 174 px e o campo de arquivo 22 px; as listagens quebravam letra por letra;
  o menu ocupava até 223 px; e o dedo não rolava a tela por cima do PDF, por causa do
  `touch-action: none` que servia para marcar.
- **12h12.** O Edwu aprovou as correções e as três escolhas recomendadas: botão "Menu",
  listagens em cartões e "Marcar área" para marcar o PDF no toque (ADR 0033). Os gestos têm
  teste E2E com toque emulado; falta testar num aparelho.

## 16/12/2026 — Textos do cadastro (tarde)

- **13h40.** O Edwu aprovou a prioridade 1 da crítica de design e os ajustes de texto do
  cadastro (branch `feat/menu-principal`, a partir de `fix/responsividade`). Entraram os
  rótulos sem dois-pontos, a retirada dos placeholders e o resumo das regras de senha. O "sign
  in" já estava traduzido desde a branch `fix/allauth-em-ingles`. O menu novo espera o Edwu
  ver a proposta.

## 16/12/2026 — Menu principal (tarde)

- **14h25.** O Edwu aprovou a proposta do menu: destinos de trabalho na barra e o resto em
  "Minha conta" (ADR 0034). O E2E mostrou que dois testes de cadastro procuravam o campo pelo
  rótulo "Senha:", com os dois-pontos que saíram mais cedo; foram ajustados. Suíte inteira e
  E2E passando.

## 16/12/2026 — Cabeçalho sem o friso (noite)

- **19h30.** Vendo os prints do menu novo, o Edwu perguntou para que servia a faixa colorida no
  topo. Era só decoração (ADR 0029) e ele pediu para tirar (ADR 0035).

## 16/12/2026 — Ajustes da crítica de design (tarde e noite)

- **15h11.** Na branch `feat/ajustes-de-design`, as duas decisões novas foram mostradas ao Edwu
  em imagem antes de implementar: as notas em botões e uma cor de perigo diferente do vermelho
  da marca. Os demais ajustes entraram enquanto isso. O contraste do texto cinza foi medido nas
  telas e já passava (5,89:1 no pior caso), então a cor não mudou.
- **19h28.** O Edwu aprovou as duas. Entraram os rádios de 0 a 200 com o nome do nível, o total
  preso embaixo da tela e o vinho `#8e1f4f` para perigo e erro (ADR 0036).

## 16/12/2026 — Textos legais (noite)

- **19h58.** O Edwu aprovou as recomendações para o que só o Edwu podia decidir nos textos legais:
  nome do controlador, contato, prazos dos logs e dos backups, confirmação de identidade e
  fornecedores (ADR 0037, branch `doc/textos-legais`). A política dizia que os dados de uma conta
  excluída saíam na hora, o que não vale para os backups, e isso foi corrigido. Os textos
  continuam rascunho até uma revisão jurídica.

## 16/12/2026 — Redações corrigidas no popular_dev (noite)

- **20h10.** O Edwu perguntou se o gerador de exemplos incluía redações corrigidas e pediu para
  acrescentar. Como a correção só abre depois do prazo, o comando cria uma atividade encerrada
  com o relógio recuado, e passou para o módulo `denuncias` por causa das camadas (ADR 0038).
- **20h32.** O Edwu aprovou o ADR 0038 e pediu o PR. A branch foi refeita sobre a `main`, como
  `feat/popular-dev-correcoes-main`.
## 16/12/2026 — Correção sem a lista de marcadores (noite)

- O Edwu pediu para tirar a lista de marcadores da coluna direita. Ela tinha o único botão de
  remover e o único lugar com o comentário das áreas do PDF, então os dois foram para um painel
  aberto pelo selo do marcador ou pela área. A lista continua para o leitor de tela (ADR 0043,
  aprovado pelo Edwu). Em seguida o Edwu pediu o mesmo na tela de resultado.

## 16/12/2026 — Procedimento de atendimento ao titular (noite)

- **20h25.** Uma revisão do repositório apontou que o atendimento a pedidos de dados dependia de um
  processo externo que ainda não estava escrito (risco R10). O procedimento foi escrito em
  `docs/procedimento-atendimento-titular.md`, a partir do ADR 0037: canal único com protocolo,
  confirmação pelo email da conta ou, para o responsável, pelo professor da turma, ficha do
  atendimento, prazo de 15 dias e escalonamento. As decisões novas estão no ADR 0039, aprovado pelo Edwu
  em seguida. As mudanças pedidas ao sistema só foram listadas.

## 16/12/2026 — Escopo do monitoramento (noite)

- **20h36.** Foram comparados três níveis de monitoramento para o primeiro deploy (mínimo,
  intermediário e completo), com custo e esforço estimados. O Edwu escolheu o mínimo viável:
  alarmes do Lightsail, monitor externo, ping por rotina agendada, alerta de disco e aviso de
  denúncia perto do prazo. O resto fica para a fase 2 (ADR 0042, branch
  `doc/adr-0040-monitoramento`). Só a decisão foi registrada; nada foi implementado.

## 16/12/2026 — Criptografia dos PDFs (noite)

- **20h36.** Para o checklist do deploy, o Edwu escolheu como proteger os PDFs em repouso: um
  disco de bloco extra do Lightsail, que a AWS documenta como criptografado por padrão (o disco
  do sistema não tem essa confirmação), e backup cifrado com age. A criptografia por arquivo na
  aplicação ficou de fora por ora (ADR 0041, PR 32).

## 20/12/2026 — Lista de links das páginas legais

- **16h20.** O Edwu notou que as páginas de termos de uso e de privacidade estavam com a lista de
  links do topo desalinhada e com marcadores. A causa: a regra de listas do texto corrido
  (`disc` e recuo) também valia para a navegação dentro dele. A regra foi limitada para a
  navegação ficar sem marcadores. O aceite dos termos já é obrigatório no cadastro (campo
  `aceita_termos` exigido), então nada mudou nisso.

- **16h50.** O Edwu pediu telas de notas para o professor acompanhar a turma e todas as
  turmas que leciona. O escopo (métricas, filtros, privacidade e gráficos) foi proposto e
  aprovado antes do código (ADR 0044). Entrou o painel `/painel/notas/` e a tela de cada
  turma, com as médias, a competência mais fraca, a distribuição, a evolução por atividade
  e a tabela de alunos. Os gráficos são tabelas com barras em SVG, sem biblioteca, por causa
  da CSP e do leitor de tela. Os testes de PostgreSQL 18 e de textos em inglês do cadastro
  falharam no ambiente de teste da sessão (PostgreSQL 16 e sem gettext), não por esta mudança.

## 21/12/2026 — Painel de evolução do aluno

O Edwu pediu um painel para o aluno acompanhar a própria evolução. Reaproveitei o estilo do
painel do professor (ADR 0044): tabelas com barras SVG, sem JavaScript. O aluno vê só as
próprias correções concluídas, sem comparação com a turma. Registrado no ADR 0045 como
proposta, a confirmar pelo Edwu.

## 21/12/2026 — Tabelas quebrando no meio da palavra

O Edwu mandou o print de "Sua evolução" com colunas quebrando letra por letra ("Médi/a",
"200/,0"). A causa era `overflow-wrap: anywhere` nas células das tabelas, que deixa a coluna
encolher até um caractere. Troquei por `break-word`, dei largura mínima à primeira coluna e
usei `whitespace-nowrap` do Tailwind na coluna de variação (uma classe própria só para isso
foi revista e retirada, porque o sistema usa utilitários para uma propriedade só). Na revisão
das classes, a única outra fora do padrão era `redacao-trecho`, sem estilo no CSS, que saiu.

## 21/12/2026 — Redesign em cartões de relevo

O Edwu pediu um redesign completo, com os cartões e elementos visuais da exploração com o
Thot, primeiro numa prévia e depois no sistema. Aprovada a prévia, ele pediu para tirar o
mascote e o friso colorido do topo. Apliquei só pelo CSS do design system: cartões, fichas,
tabelas e listas com borda de tinta e moldura dupla, botões e campos em relevo, avisos e
etiquetas com borda, fio azul sob o cabeçalho e grão de papel no fundo. Nenhum texto, rota ou
marcação mudou. Conferi o contraste das etiquetas e olhei as telas do aluno no navegador.
Registrado no ADR 0046.

## 21/12/2026 — Avisos no site (sininho)

- **13h05.** O Edwu pediu um sistema de notificações. Propus os eventos e três formatos; ele
  escolheu **só dentro do site**, sem email, para não depender de domínio próprio nem decidir
  agora o email de menores.
- **13h40.** Implementado no `nucleo` (tabela `nucleo_aviso`, sem chave estrangeira, como na
  auditoria) e chamado pelos serviços de contas, redações, correção e atividades. Aluno,
  professor e administrador recebem avisos dos eventos que mudam o trabalho deles; o aviso de
  redação nova não cita o aluno. O prazo encerrado vem de um comando por hora, que não repete
  aviso. Lidos saem em 30 dias e os demais em 90, e os avisos entram no pacote de dados.
  Registrado no ADR 0047, com os eventos e prazos pendentes de revisão do Edwu.

## 22/12/2026 — Template de email

- **00h04.** O Edwu pediu o design de um template de email. Fiz uma base em tabelas com
  estilos inline (600px, só tema claro, fontes do sistema como alternativa) no estilo do
  site, com versão em texto. O logo vai em PNG, porque clientes de email não leem SVG.
- **00h12.** Ele dispensou o ADR (é só layout) e pediu para ligar o template. Ligados o
  aviso ao professor, a confirmação de email e a redefinição de senha; o envio passou a
  ser `nucleo.servicos.enviar_email`. Os outros emails do allauth seguem em texto.

- **12h15.** O Edwu viu que o email "Conta já existente" ainda chegava em texto simples.
  Ligado o template também a ele e ao "Não encontramos sua conta" (redefinição de senha
  com email sem conta). Os demais emails do allauth (avisos de troca de senha, email e MFA)
  não são enviados pelo sistema hoje.

- **13h40.** O Edwu pediu um painel de administração no próprio Escriba, para criar
  cadastros, ver a auditoria e outras informações sem o `/admin/` do Django. Li "campos"
  como cadastros (principalmente o campus). Saiu um plano em 6 fases (campus, auditoria,
  usuários e turmas, redefinição de MFA, painel de situação e desligar o `/admin/`) com 9
  decisões, que ele aprovou como recomendadas. Registrado no ADR 0048; a implementação vai
  em PRs separados.

## 22/12/2026 — Gestão de campus pelo administrador

- **13h55.** Primeira fase do painel de administração próprio (ADR 0048): o administrador
  cria, renomeia e exclui campus em `/administracao/campus/`, sem o `/admin/` do Django. A
  exclusão só vale para campus sem turmas, arquivadas inclusive, e nomes repetidos são
  recusados sem diferenciar maiúsculas. Cada ação grava um evento na auditoria (migração
  `nucleo` 0012). O `/admin/` segue ligado até as demais fases.

## 22/12/2026 — Tela da trilha de auditoria

- **14h00.** Segunda fase do painel de administração próprio (ADR 0048): o administrador
  lê a trilha em `/administracao/auditoria/`, com filtros por evento, período, quem fez e alvo,
  50 por página. Os nomes de contas, campi e turmas são resolvidos na hora; conta excluída
  aparece só pelo número, assim como redações, correções, atividades e denúncias. Abrir a tela
  grava um evento (migração `nucleo` 0013). Os testes locais passaram, menos o que exige
  PostgreSQL 18 (o ambiente tinha o 16); o CI confere com o 18.

## 22/12/2026 — Consulta de professores, turmas e contas

- **14h15.** Fase 3 do ADR 0048: o administrador passa a consultar professores, turmas
  (filtro por campus e arquivadas) e o cadastro de cada conta, com atalhos para aprovar, trocar
  turma e atender pedidos de dados. Sem conteúdo de redações ou atividades. Os testes locais
  passaram, menos o que exige PostgreSQL 18 (o ambiente tinha o 16); o CI confere com o 18.

## 22/12/2026 — Redefinição de MFA pelo administrador

- **14h30.** Fase 4 do ADR 0048: o administrador redefine o MFA de outra conta pelo próprio
  Escriba, com reautenticação. Saem o autenticador, os códigos de recuperação (o allauth os
  reaproveitaria na ativação seguinte) e as sessões abertas; a pessoa recebe um email; o evento `mfa_desativado` leva o
  administrador como ator. A própria conta fica de fora.

## 22/12/2026 — Painel de situação do administrador

- **14h55.** Fase 5 do ADR 0048: o administrador vê num só lugar o que está pendente, quem está
  sem MFA e quando cada expurgo rodou. Como um expurgo sem nada a apagar não deixava rastro,
  cada execução passou a ser registrada numa tabela própria, fora da auditoria. Os testes
  locais passaram, menos o que exige PostgreSQL 18 (o ambiente tinha o 16); o CI confere com o 18.

- **15h05.** Registros da auditoria ajustados: a tela da trilha passou a registrar só a abertura,
  e não cada filtro ou página, e abrir o cadastro de uma conta passou a ficar registrado. O Edwu
  também manteve as demais escolhas da consulta de usuários e turmas; tudo está no ADR 0048.

## 22/12/2026 — Fim do /admin/ do Django

- **15h10.** Fase 6 do ADR 0048, a última: o `/admin/` sai do sistema. Antes, duas coisas que só
  existiam por lá ou que faltavam para não ficar trancado do lado de fora: o administrador marca
  um email como verificado pelo próprio Escriba, e o comando `recuperar_administrador` devolve o
  acesso ao único administrador que perder o autenticador e os códigos. Os testes passaram com o
  PostgreSQL 18.

## 22/12/2026 — Email quando a correção sai

- **15h20.** O aluno passa a receber um email quando a correção fica pronta, além do aviso no
  site. O email não leva nota, comentário nem nome do professor, só o link, e sai uma vez por
  redação, mesmo que o professor reabra (ADR 0052). Os testes passaram com o PostgreSQL 18.

## 22/12/2026 — Página de erro 500

- **15h23.** Uma falha interna mostrava a página crua do Django, em inglês. Agora há uma página do
  Escriba, sem menu (o Django a renderiza sem saber quem está conectado), que pede para conferir
  o envio antes de repetir (ADR 0053).

## 22/12/2026 — Aluno em várias turmas

- **15h25.** O aluno deixou de ter uma turma só (ADR 0049), dentro das melhorias do aluno que o
  Edwu pediu sem precisar decidir cada escolha. A turma virou uma tabela de vínculo, com os dados
  copiados nas migrações, e a ida e a volta foram conferidas com dados antigos. A escolha menos
  óbvia: quando a mesma atividade vale para duas turmas do aluno, a redação é uma só e fica na
  que o aprovou primeiro. Os testes passaram com o PostgreSQL 18.

## 22/12/2026 — Rascunho automático e contador na redação

- **15h46.** Melhorias pedidas para o aluno: o texto não se perde mais se a aba fechar ou a sessão
  terminar antes do envio, e a tela mostra palavras e linhas, com o limite do ENEM. O Edwu
  deixou as escolhas com o assistente, registradas no ADR 0050. O teste no navegador mostrou que
  recarregar a página logo depois de digitar podia trazer o texto antigo, porque a página nova
  chegava antes do salvamento; a aba passou a guardar esse resto.

## 22/12/2026 — Reescrita da redação corrigida

- **17h.** Última das melhorias pedidas para o aluno: depois de corrigida, a redação pode ser
  reescrita e as versões comparadas (ADR 0051, escolhas delegadas pelo Edwu). Cada versão é uma
  linha com a própria correção, então nada da anterior se perde. A escolha que mais pesa: só a
  primeira versão conta nas notas dos painéis.

## 22/12/2026 — Resumo diário ao professor

- **17h35.** Primeira das melhorias do professor feita nesta etapa: um email por dia com as
  redações novas, só quando há alguma (ADR 0057, escolhas delegadas pelo Edwu). A marca fica em
  cada redação, para uma falha de envio não perder nada. O agendamento fica para o deploy.

## 22/12/2026 — Filtros em "Redações recebidas"

- **17h30.** Melhoria pedida para o professor: a lista de redações
  ganhou filtros por turma e situação e passou a ter páginas (ADR 0055, escolhas delegadas pelo
  Edwu). Cada versão reescrita continua numa linha própria, para que a situação dela apareça.

## 22/12/2026 — Notas em planilha

- **17h36.** O professor passa a baixar as notas das turmas (ADR 0056, escolhas delegadas pelo
  Edwu). O que pesou: o arquivo leva dados de adolescentes para fora do sistema, então saem só
  nome, matrícula e notas, cada exportação vai para a auditoria e nenhum texto digitado vira
  fórmula na planilha.

## 22/12/2026 — Prazo estendido para um aluno

- **18h.** Melhoria pedida para o professor: dar mais tempo a um aluno sem mudar o prazo da
  turma toda (ADR 0058, escolhas delegadas pelo Edwu). O prazo individual vale em todo lugar em
  que o prazo decide algo para aquele aluno, inclusive o momento em que a redação dele pode ser
  corrigida; depois que a correção começa, não muda mais.

## 22/12/2026 — Níveis de desempenho e motivos de nota zero

- **17:45** — Cada competência passou a mostrar o que significa cada nível, e a redação
  inteira pode receber zero com um motivo registrado (ADR 0054, escolhas delegadas pelo
  Edwu). Os textos foram copiados da cartilha do Enem 2026, baixada do site do Inep, e não
  escritos de memória. A escolha que mais pesa: o motivo zera as cinco notas, e o aluno o vê.

## 22/12/2026 — Revisão visual das telas novas

- **19:50** — As telas que entraram no dia (administração, aluno e professor) foram capturadas
  no computador e no celular, com dados de teste, e os defeitos de layout corrigidos. Nenhuma
  regra nem identidade visual mudou. As tabelas com muitas colunas continuam com rolagem
  lateral no celular. A verificação com o NVDA segue pendente.

## 22/12/2026 — revisão dos textos legais

Os textos públicos e a avaliação de riscos foram conferidos contra o código e contra a LGPD e o
ECA Digital. Várias funções novas não apareciam neles, e uma frase sobre denúncias estava
errada: quando a exclusão é pedida ao administrador, o nome e o email ficam nos pedidos ainda
sem resposta. A frase que dava "cumprir a lei" como motivo dos registros técnicos virou
legítimo interesse, porque o dever de guarda do Marco Civil vale para empresas. Continua sem
regra sobre uso abusivo do canal de denúncia (ECA Digital, arts. 32 e 33), e a revisão
jurídica segue pendente.

## 22/12/2026, 23h55: painéis interativos

O Edwu pediu um redesign "mais interativo" e aprovou um protótipo com os três painéis. Foram
implementados como no protótipo (ADR 0059): pendências que se resolvem na própria tela, atalhos
com contagem e busca, filtro por turma, abas e gráfico de notas, e a barra de entregas por turma,
que é função nova. Ficou tudo em templates com um JavaScript pequeno, sem mudar a CSP, e a página
funciona sem ele. As escolhas fora do protótipo estão no item 6 do ADR e aguardam a revisão dele.

Problemas no caminho: o axe-core acusou rótulos diferentes do texto visível e um contraste baixo
durante a animação de abertura; os dois foram corrigidos. Dois testes E2E de PDF falham no
ambiente na nuvem também sem esta mudança.

## 23/12/2026, 0h50: visual das páginas legais

A pedido do responsável pelo projeto, termos, privacidade e "Segurança e riscos" ficaram mais
fáceis de ler: abas entre as páginas, índice das seções, folha com as seções separadas e
rótulos em destaque nas listas do tipo "assunto: explicação". O texto não mudou. Conferido em
1280px e 375px; NVDA não foi testado.

## 23/12/2026, 0h56: página de denúncia e contato

A pedido do responsável pelo projeto, a página de denúncia foi reorganizada: formulário numa
folha, assunto em cartões com explicação, quadro "Depois de enviar" e as mesmas abas das
páginas legais. Campos, regras e prazos do canal não mudaram. De passagem, foi corrigida a
borda de erro dos campos, que não aparecia em nenhum formulário. Conferido em 1280px e 375px;
NVDA não foi testado.

## 23/12/2026, 1h14: limite de tamanho dos envios

O responsável pelo projeto pediu um limite nos envios também no navegador. O servidor já
recusava PDF e imagem grandes, mas só depois do upload inteiro. Agora a tela recusa na
escolha do arquivo, e o servidor ganhou um teto de 12 MB para a requisição toda, para não
gravar em disco um envio enorme (ADR 0060). No deploy, o Caddy precisa do mesmo teto.

## 23/12/2026, 1h22: teto de envio e escolhas dos painéis aprovados

O responsável pelo projeto revisou e aprovou o teto de 12 MB por requisição e as escolhas dos
painéis interativos feitas na implementação; os ADRs 0060 e 0059 foram atualizados.

## 23/12/2026, 1h50: regra contra o uso abusivo do canal de denúncia

O ECA Digital pede que se diga o que é abuso do canal e quais as sanções, com recurso, e o
Escriba não tinha regra. O responsável pelo projeto aprovou a proposta com advertência,
suspensão da conta inteira por 7 dias e encerramento em 12 meses, registrada no ADR 0061. O
administrador abre o caso sobre uma denúncia, a pessoa é avisada e pode recorrer em 10 dias, e
a conta é bloqueada só depois disso, salvo abuso grave. As escolhas feitas na implementação
estão no item 7 do ADR e aguardam revisão.

## 23/12/2026, 2h05: escolhas da regra de uso abusivo aprovadas

O responsável pelo projeto revisou e aprovou as escolhas feitas na implementação da regra contra
o uso abusivo do canal de denúncia; o ADR 0061 foi atualizado.

## 23/12/2026 (quarta-feira), 16h: modo escuro

O responsável pelo projeto aprovou a proposta do modo escuro: seguir o aparelho, com a escolha
em "Minha conta", folha da redação escura e contornos dourados (ADR 0062). As cores são só
tokens, então os componentes não mudaram. A logo do tema claro que aparecia na página inicial
foi trocada pela versão escura, como a do cabeçalho.

## 23/12/2026 (quarta-feira), 22h50: escolhas do modo escuro aprovadas

O responsável pelo projeto revisou e aprovou as escolhas feitas na implementação do modo
escuro; o ADR 0062 foi atualizado.

## 23/12/2026 (quarta-feira), 23h: texto mínimo de 14px

Uma auditoria do design system achou textos de 12px e 13px em etiquetas, selos, rótulos, no
nível das notas e nos emails, apesar da regra de 14px. O responsável pelo projeto pediu o
aumento (ADR 0063). O catálogo `/design/` passou a mostrar os cinco tipos de marcador usados
na correção, e não mais as competências do ENEM.

## 23/12/2026 — Workflows para a varredura de segurança (noite)

- O Edwu pediu uma varredura do repositório inteiro com o Claude Security. O plugin precisa dos
  workflows do Claude Code, que não estavam ligados nas sessões na nuvem. A branch
  `claude/project-thread-zft6id` adiciona `.claude/settings.json` com `enableWorkflows`, para a
  varredura ser feita em uma sessão nova. Nada muda no sistema.

## 23/12/2026 (quarta-feira), 23h30: revisão dos textos da interface

O responsável pelo projeto pediu a revisão dos textos de erros e telas vazias, cadastro e
login, envio da redação e correção, e aprovou as sugestões. As mensagens passaram a dizer o
próximo passo, e o vocabulário ficou um só: email, Criar conta, verificação em duas etapas e
Situação (ADR 0064). Os termos diferentes vinham quase todos do catálogo do django-allauth,
agora coberto pelo catálogo do projeto. A revisão também achou um rótulo quebrado para o
leitor de tela no botão de remover marcadores repetidos, e mensagens da correção que citavam
campos que não aparecem na tela. O "Lembrar de mim" citado na revisão não precisou de ajuste:
a opção já tinha sido retirada (ADR 0030).

## 23/12/2026 (quarta-feira), 23h: descrição do nível na própria nota

O responsável pelo projeto pediu um redesenho da escolha de notas. A premissa de que a nota do
ENEM começa em 200 e é descontada foi conferida na cartilha de 2026 e não procede, então nada
vem marcado. O botão "Sem nota" saiu sem mudar o sentido de "não avaliado", e a lista de níveis
deu lugar a uma dica em cada nota (ADR 0065). Falta o teste com o NVDA.

## 25/12/2026 (sexta-feira), 0h30: limites contra a derrubada do site

Uma varredura de segurança do repositório apontou pontos em que um único usuário podia parar o
site, esgotar memória ou disco, ou travar telas de uma turma. Os apontamentos foram conferidos no
código e o responsável pelo projeto pediu primeiro as correções de disponibilidade. Entraram os
tetos do ADR 0066, com testes, e ele aprovou os valores.

## 25/12/2026 (sexta-feira): proteção do cadastro e cota de textos

O responsável pelo projeto decidiu as três questões que a revisão de segurança tinha deixado para
ele: o cadastro não revela na tela que uma matrícula está em uso, conta sem email confirmado é
apagada em 3 dias e cada professor tem cota no banco de textos (ADR 0068). A primeira versão do
aviso reaproveitava o caminho do allauth para email repetido, que também mandava um aviso de "conta
já existente" a quem não tinha conta; o teste do limite de envios mostrou o segundo email, e o
adaptador passou a trocá-lo pelo aviso certo.

## 25/12/2026 (sexta-feira), 9h45: privacidade

Segundo lote da varredura de segurança: metadados nos arquivos enviados, páginas e texto que
ficavam no navegador depois de sair, acessos sem registro na auditoria, o tema de atividade
futura na exportação de dados e a senha das contas de exemplo. As escolhas estão no ADR 0067,
que aguarda a revisão do responsável pelo projeto.

## 25/12/2026 (sexta-feira), 10h35: ADRs 0067 e 0068 aceitos

O responsável pelo projeto revisou e aprovou as escolhas feitas nos dois lotes de segurança.

## 25/12/2026 (sexta-feira): últimos apontamentos fora do deploy

O responsável pelo projeto pediu a correção de todos os apontamentos que não dependem do deploy.
Entraram as mudanças do ADR 0069, que aguarda a revisão dele. A falha conhecida no Pillow segue
sem versão corrigida publicada; ela está no `ImageMath`, que o projeto não usa.

## 25/12/2026 (sexta-feira), 10h45: ADR 0069 aceito

O responsável pelo projeto revisou e aprovou as escolhas do último lote de segurança.

## 25/12/2026 (sexta-feira): criar atividade em passos

A pedido do responsável pelo projeto, a tela de nova atividade foi refeita: ele apontou que o
professor escolhia os textos sem ler o conteúdo, e a proposta aprovada em protótipo virou o
ADR 0071. O professor escolhe a temática, copia um tema ou escreve um novo com os
textos e define turmas e prazo. O banco de textos motivadores saiu.

## 25/12/2026 (sexta-feira), 15h35: ADRs 0045 e 0065 aceitos

O responsável pelo projeto aprovou o painel de evolução sem a média da turma. Aprovou também
os dois efeitos da nota com descrição em dica: uma nota marcada pode ser trocada, mas não
volta a ficar em branco, e no toque ler a descrição marca a nota.

## Pendências em aberto

- Riscos aceitos nos ADRs 0023 e 0024, a rever antes do primeiro usuário real (os do 0022
  foram revistos no ADR 0030); passkey, revisão dos textos de termos, privacidade e riscos;
  agendamento diário de `excluir_denuncias_vencidas`, `expurgar_auditoria`,
  `expurgar_avisos`, `expurgar_rascunhos`, `expurgar_contas_nao_confirmadas` e `enviar_resumo_diario` (de manhã), e de hora em
  hora de `avisar_prazos`, no deploy.
- No deploy: rotação dos logs do servidor em 6 meses e descarte de backups e snapshots em 30
  dias, como promete a política de privacidade (ADR 0037).
- Verificação manual com o NVDA antes de deploys que mudem as telas de marcação (ADR 0016).
- Frases do allauth que aparecem em inglês, como "sign in" no cadastro (ADR 0027).
- Próximos passos: o deploy no Lightsail.

## 25/12/2026 — Redesign da tela de escrever redação

- A tela em que o aluno escreve era uma coluna só: para reler os textos motivadores era
  preciso sair dela, e a contagem de linhas ficava abaixo da caixa de texto. O autor
  aprovou um protótipo com o material de apoio ao lado de uma folha pautada e uma barra
  fixa com linhas, rascunho e envio, e decidiu que a mudança visual não precisa de ADR.
- Junto veio a correção anterior ao lado da folha na reescrita, e a das quebras de linha
  na tabela "Suas redações", apontadas pelo autor.
- Na mesma branch entraram os gráficos de linha da evolução do aluno e da turma, que os
  ADRs 0044 e 0045 tinham deixado para depois (ADR 0070).
- O autor notou que não dava para ver a senha digitada; os campos de senha ganharam o botão
  "Mostrar".
- O autor pediu o redesign das telas de notas, aprovou o protótipo e ele entrou na mesma
  branch (ADR 0072).
- A revisão de segurança das mudanças foi manual: o plugin claude-security não roda no
  ambiente em que o código foi escrito.


## 25/12/2026, 15h25 — aviso no lugar do gráfico e testes de login estáveis

- O autor não via o gráfico de linha de um aluno com uma única redação corrigida. O gráfico
  precisa de dois pontos, e a tela não explicava. Agora há um aviso no lugar dele, na
  evolução do aluno e na evolução por atividade do professor.
- O CI falhava às vezes no login com "Código incorreto". O sistema só aceita o código do
  período de 30 segundos em que o recebe, e o teste podia gerá-lo no fim de um período e
  enviá-lo no seguinte. A causa foi reproduzida forçando essa virada. O teste passa a
  esperar o período novo quando faltam menos de 10 segundos, e espera o login terminar
  antes de abrir outra tela. A regra de login não mudou.
- A revisão de segurança foi manual: o plugin claude-security não roda no ambiente em que o
  código foi escrito.

## 25/12/2026 — ajustes dos painéis e página inicial

- O autor pediu uma auditoria visual e aprovou os ajustes propostos para os painéis e uma
  página inicial que mostra uma redação corrigida. As escolhas estão no ADR 0073, que
  ele revisou e aprovou no mesmo dia.
- Na comparação das telas apareceram dois efeitos do redesign das notas (ADR 0072) nos
  painéis, por classes de CSS com o mesmo nome. Foram corrigidos.
- O Docker não sobe na máquina usada, com a virtualização desligada. As telas foram conferidas
  com os templates renderizados e dados fictícios; os testes ficaram para o CI.

## 27/12/2026 — envio de PDF no site de teste

- O autor relatou que o site de teste não lia os PDFs enviados. A causa: o sanitizador roda
  num Python isolado (`-I`), que ignora o caminho onde a Vercel põe as dependências, e não
  achava o pikepdf. A mesma falha foi reproduzida com um Python sem a biblioteca.
- O processo filho passa a receber só as pastas das bibliotecas de PDF, no fim do caminho de
  busca. O isolamento da ADR 0017 continua: ambiente vazio, limites de recursos e rede
  desligada. A falha não aparecia antes porque o erro do processo era descartado; agora vai
  para o log o código de saída e o tipo da exceção.
- A revisão de segurança foi manual: o plugin claude-security não roda no ambiente em que o
  código foi escrito.
