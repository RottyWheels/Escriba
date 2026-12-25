# Registro de decisões arquiteturais (ADRs)

## Características arquiteturais

Os ADRs 0001 a 0010 registram cada um uma característica arquitetural do novo RedaWrite, escolhida a partir dos requisitos, no formato de Michael Nygard (contexto, decisão, consequências). As três primeiras são as características motoras; a viabilidade funciona como limite para as demais.

| ADR | Característica | Categoria | Papel |
| --- | --- | --- | --- |
| [0001](0001-seguranca.md) | Segurança (autenticação e autorização) como característica motora | Transversal | Motora (1 de 3) |
| [0002](0002-integridade-de-dados.md) | Integridade de dados (confiabilidade) como característica motora | Operacional | Motora (2 de 3) |
| [0003](0003-testabilidade.md) | Testabilidade como característica motora | Estrutural | Motora (3 de 3) |
| [0004](0004-manutenibilidade.md) | Manutenibilidade | Estrutural | Complementar |
| [0005](0005-usabilidade-e-acessibilidade.md) | Usabilidade e acessibilidade | Transversal | Complementar |
| [0006](0006-privacidade.md) | Privacidade | Transversal | Complementar |
| [0007](0007-auditabilidade.md) | Auditabilidade | Transversal | Complementar |
| [0008](0008-extensibilidade.md) | Extensibilidade | Estrutural | Complementar |
| [0009](0009-disponibilidade.md) | Disponibilidade | Operacional | Complementar (implícita) |
| [0010](0010-viabilidade.md) | Viabilidade (custo e esforço) | Transversal | Complementar (limite) |

Características avaliadas e deixadas de fora nesta versão: portabilidade, escalabilidade, elasticidade, desempenho, interoperabilidade, localização e recuperabilidade. Os motivos estão no documento de características arquiteturais.

## Estilo arquitetural

| ADR | Decisão |
| --- | --- |
| [0011](0011-monolito-modular.md) | Monólito modular com quatro módulos por domínio |

Estilos comparados e descartados: camadas, baseada em serviços, microkernel, microsserviços, orientada a eventos, pipeline e baseada em espaço. O ADR 0011 resume a comparação e aponta para o documento de estilos arquiteturais.

## Tecnologia

| ADR | Decisão |
| --- | --- |
| [0012](0012-django-backend.md) | Django como framework do backend (6.1, depois 6.2 LTS) |
| [0013](0013-frontend.md) | Frontend com templates Django, HTMX 2, Alpine.js, PDF.js e Tailwind CSS 4 |
| [0014](0014-postgresql.md) | PostgreSQL 18 como banco de dados em todos os ambientes |
| [0015](0015-hospedagem-aws-lightsail.md) | Hospedagem no Amazon Lightsail em São Paulo, começando no plano gratuito da AWS |

Opções de backend descartadas: Spring Boot com Spring Modulith, ASP.NET Core, Laravel, NestJS e Ruby on Rails. Opções de frontend descartadas: SPA (React, Vue, Svelte), bibliotecas de anotação dependentes de React ou pagas, Bootstrap, daisyUI, Pico CSS e Open Props. Banco descartado: SQLite. Hospedagens descartadas: EC2 com RDS, Hostinger, Oracle Always Free, Fly.io, Railway, Render, Neon e Supabase.

## Práticas de engenharia e segurança

| ADR | Decisão |
| --- | --- |
| [0016](0016-testes-e-ci.md) | Testes com pytest-django contra PostgreSQL, matriz de autorização, E2E com Playwright e axe-core, CI no GitHub Actions |
| [0017](0017-autenticacao-e-autorizacao.md) | Autenticação com django-allauth e MFA obrigatório para professor e admin, autorização por QuerySets com escopo, PDFs sanitizados com pikepdf |
| [0018](0018-modelo-de-dados.md) | Modelo de dados com 12 tabelas, regras declaradas no banco e só dois gatilhos |
| [0019](0019-repositorio-e-deploy.md) | Repositório público com pacote único em `src/redawrite/`, Docker Compose com Caddy e deploy aprovado pelo GitHub Actions |
| [0020](0020-eca-digital.md) | Conformidade com o ECA Digital: toda conta de aluno tratada como de adolescente, entrada na turma aprovada pelo professor, canal de denúncia e avaliação de riscos pública |
| [0021](0021-nome-escriba.md) | O sistema passa a se chamar Escriba; pacote `src/escriba/`, sem mudar tabelas nem `app_label` |
| [0022](0022-decisoes-de-implementacao.md) | Decisões de implementação de contas, turmas e atividades aprovadas pelo Edwu: limites, regras de acesso, eventos de auditoria, infraestrutura, design system e riscos aceitos |
| [0023](0023-decisoes-do-modulo-de-redacoes.md) | Decisões de implementação do módulo de redações aprovadas pelo Edwu: sanitização dos PDFs, restrições e gatilho, auditoria dos acessos, rotas e riscos aceitos |
| [0024](0024-decisoes-do-modulo-de-correcao.md) | Decisões de implementação do módulo de correção aprovadas pelo Edwu: tipos de marcador, rascunho e conclusão, auditoria, PDF.js e Vitest, e riscos aceitos |
| [0025](0025-mensagens-e-i18n.md) | Texto para o usuário gerado no backend com o i18n do Django (gettext, `{% translate %}` e catálogo `.po`), JavaScript recebendo o texto do servidor e código estável em cada erro de regra |
| [0026](0026-decisoes-do-canal-de-denuncia.md) | Decisões de implementação do canal de denúncia e das páginas públicas aprovadas pelo Edwu: módulo `denuncias`, protocolo, proteção contra spam, tratamento pelo administrador, email da resposta e textos legais em rascunho |
| [0027](0027-decisoes-dos-testes-e2e.md) | Decisões de implementação dos testes E2E aprovadas pelo Edwu: pasta `e2e/`, grupo de dependências, axe-core conferido por hash, alvo e serviço `e2e`, TOTP real, escopo do axe e job no CI |
| [0028](0028-decisoes-da-retencao-de-denuncias-e-auditoria.md) | Decisões dos prazos de guarda e de resposta aprovadas pelo Edwu: expurgo da auditoria pelo gatilho com piso de 183 dias, 1 ano para registros de acesso e 5 anos para o resto, exclusão das denúncias vencidas e prazo de 15 dias destacado na fila |
| [0029](0029-decisoes-da-identidade-visual.md) | Decisões de implementação da identidade visual aprovadas pelo Edwu: cabeçalho e friso, página atual na navegação, padrões de tela, ações como botões e telas do allauth |
| [0030](0030-decisoes-dos-riscos-aceitos.md) | Revisão de três riscos aceitos (sessão de 12 horas sem "Lembrar de Mim", imagens regravadas sem metadados, limite de tentativas do código da turma) e correção de nome e matrícula pelo administrador |
| [0031](0031-decisoes-do-atendimento-cadastro-e-csp.md) | Decisões do atendimento a pedidos de dados, do cadastro por perfil, do destino do login, do email ao professor e da CSP em bloqueio |
| [0032](0032-menu-flutuante-de-marcadores.md) | Menu flutuante de marcadores junto da seleção no texto e no PDF, com atalho Alt+M e Esc |
| [0033](0033-responsividade-no-celular.md) | Menu atrás de um botão, listagens em cartões e marcação do PDF por um modo, no celular |
| [0034](0034-menu-principal-e-minha-conta.md) | Menu principal só com os destinos de trabalho (Turmas, Atividades, Redações) e os itens de conta num menu "Minha conta" |
| [0035](0035-cabecalho-sem-friso.md) | Cabeçalho sem o friso de pigmentos, revendo esse ponto do ADR 0029 |
| [0036](0036-ajustes-da-critica-de-design.md) | Ajustes da crítica de design: notas em botões de opção com o total preso embaixo, cor de perigo vinho, listas mais curtas no celular e ajustes na tela da turma |
| [0037](0037-decisoes-dos-textos-legais.md) | Decisões dos textos legais: controlador e contato, prazos dos logs e dos backups, confirmação de identidade e fornecedores nomeados, com os textos ainda em rascunho |
| [0038](0038-redacoes-corrigidas-no-popular-dev.md) | Redações corrigidas no `popular_dev`: atividade encerrada criada com o relógio recuado e comando movido para `denuncias` |
| [0039](0039-procedimento-de-atendimento-ao-titular.md) | Procedimento de atendimento ao titular: canal único com protocolo, confirmação pelo email da conta ou pelo professor, ficha do atendimento, prazo de 15 dias e escalonamento |
| [0040](0040-isolamento-do-sanitizador-de-pdf.md) | Sanitizador e desenhador de PDF num container separado, sem rede, sem volumes e com privilégios mínimos, no deploy |
| [0041](0041-criptografia-dos-pdfs-em-repouso.md) | Os PDFs e o banco ficam num disco de bloco extra do Lightsail, criptografado por padrão, com backup cifrado com age; sem criptografia por arquivo na aplicação |
| [0042](0042-escopo-do-monitoramento.md) | Escopo do monitoramento no primeiro deploy: nível mínimo viável (alarmes do Lightsail, monitor externo, ping por rotina, alerta de disco, aviso de denúncia perto do prazo), com o resto na fase 2 |
| [0043](0043-remover-marcador-pelo-selo.md) | Tela de correção sem a lista de marcadores na coluna: comentário e botão de remover num painel aberto pelo selo do marcador ou pela área no PDF |
| [0044](0044-painel-de-notas-do-professor.md) | Painel de notas do professor: médias, competência mais fraca, distribuição, evolução e alunos por turma e geral, só correções concluídas, gráficos em tabelas com barras SVG |
| [0045](0045-painel-de-evolucao-do-aluno.md) | Painel de evolução do aluno: notas por redação, variação e competências, só as próprias correções concluídas, sem comparação com a turma |
| [0046](0046-redesign-em-cartoes-de-relevo.md) | Redesign visual em cartões de relevo: bordas de tinta, moldura dupla, botões e campos em relevo, fio azul sob o cabeçalho, grão de papel; sem mascote e sem friso no topo |
| [0047](0047-avisos-no-site.md) | Avisos no site (sininho) para aluno, professor e administrador, sem email, com guarda de 30 dias para lidos e 90 para os demais |
| [0048](0048-painel-de-administracao-proprio.md) | Painel de administração próprio (campus, auditoria, usuários e turmas, redefinição de MFA, situação) e desligamento do /admin/ do Django, em 6 PRs |
| [0049](0049-aluno-em-varias-turmas.md) | Aluno em várias turmas: tabela de vínculo, cada entrada aprovada pelo professor da turma, uma redação por atividade e telas do administrador para incluir e retirar |
| [0050](0050-rascunho-automatico-e-contador.md) | Rascunho automático da redação guardado no servidor e contador de palavras e linhas, com estimativa das 30 linhas do ENEM |
| [0051](0051-reescrita-da-redacao-corrigida.md) | Reescrita da redação corrigida: cada versão com a própria correção, sem prazo, tela de comparação, e só a primeira versão conta nas notas |
| [0052](0052-email-da-correcao-pronta.md) | Email ao aluno quando a correção fica pronta: uma vez por redação, só o nome e o link, sem nota nem outros dados |
| [0053](0053-pagina-de-erro-500.md) | Página própria para o erro 500, no visual do 403 e 404, sem menu, sem detalhes do erro e sem consultar o banco |
| [0054](0054-niveis-de-desempenho-e-motivos-de-nota-zero.md) | Níveis de desempenho de cada competência e motivos de nota zero, com os textos da cartilha do Enem 2026; o motivo zera as cinco notas e o aluno o vê |
| [0055](0055-filtros-das-redacoes-recebidas.md) | Filtros por turma e situação (além de atividade) e 50 por página em "Redações recebidas" |
| [0056](0056-exportar-notas-em-planilha.md) | Professor exporta as notas das turmas em .xlsx: nome, matrícula e notas, sem texto nem email, sem fórmulas e com registro na auditoria |
| [0057](0057-resumo-diario-ao-professor.md) | Resumo diário ao professor: um email por dia, só quando há redações novas, com contagens por atividade e turma, sem nome de aluno |
| [0058](0058-prazo-por-aluno.md) | O professor da turma estende o prazo de uma atividade para um aluno específico, até a correção começar |
| [0059](0059-paineis-interativos.md) | Painéis interativos do administrador, professor e aluno: pendências que se resolvem na própria tela, atalhos com contagem, barra de entregas por turma e gráfico de evolução, com JavaScript próprio e sem mudar a CSP |
| [0060](0060-limite-de-tamanho-dos-envios.md) | Arquivo acima do limite é recusado no navegador ao ser escolhido, e a requisição com mais de 12 MB recebe 413 antes de ser lida |
| [0061](0061-uso-abusivo-do-canal-de-denuncia.md) | Uso abusivo do canal de denúncia: advertência, suspensão de 7 dias e encerramento em 12 meses, abuso grave direto, recurso em 10 dias, bloqueio da conta e registro por 5 anos |
| [0062](0062-modo-escuro.md) | Modo escuro: segue o aparelho, com Automático, Claro ou Escuro em "Minha conta" (cookie), folha escura e contornos dourados |
| [0063](0063-tamanho-minimo-de-texto.md) | Nenhum texto abaixo de 14px no site e nos emails, sem exceção para o selo |
| [0064](0064-vocabulario-da-interface.md) | Vocabulário da interface: email, Criar conta, verificação em duas etapas e Situação; erros e telas vazias com o próximo passo |
| [0065](0065-descricao-do-nivel-na-propria-nota.md) | Descrição do nível em uma dica na própria nota (mouse, toque e teclado) e fim do botão "Sem nota"; nada vem marcado |
| [0066](0066-limites-contra-derrubada-do-site.md) | Limites contra a derrubada do site: PDF, comparação de versões, marcadores, imagens, datas, cópia na denúncia, proxy e contas excluídas |
| [0067](0067-privacidade-no-navegador-nos-arquivos-e-na-auditoria.md) | Privacidade no navegador, nos arquivos e na auditoria: páginas sem cache, limpeza ao sair, metadados de PDF e imagens, acessos registrados e senha do `popular_dev` |
| [0068](0068-protecao-do-cadastro-e-cota-de-textos.md) | Cadastro não revela matrícula em uso (aviso por email), conta sem email confirmado apagada em 3 dias e cota de 200 textos e 500 MB por professor |
| [0069](0069-planilha-fila-envio-trocado-pdf-e-auditoria.md) | Planilha de notas, fila de professores só com email confirmado, envio trocado durante a correção, ações no PDF, contadores de limite e auditoria de downloads |
| [0070](0070-graficos-de-linha-na-evolucao.md) | Gráficos de linha na evolução do aluno e da turma, em SVG sem biblioteca, com rótulos fora do desenho e a tabela logo abaixo |
| [0071](0071-criar-atividade-em-passos-e-reaproveitar-temas.md) | Criar atividade em passos (temática, tema, turmas e prazo), temática em lista fixa, fim do banco de textos e reaproveitamento de temas, inclusive de outros professores depois de abertos |
| [0072](0072-redesign-das-telas-de-notas.md) | Redesign das telas de notas: nota principal em destaque, gráfico com pontos selecionáveis, competências em blocos, comentários à vista ao lado do texto e tabela de alunos com busca e ordenação |
| [0073](0073-ajustes-dos-paineis-e-pagina-inicial.md) | Ajustes dos painéis (cor das competências, filtros, botões e título) e página inicial com uma redação corrigida |

Para registrar uma nova decisão, copie o formato de um ADR existente com o próximo número. Um ADR aceito não é editado: se a decisão mudar, crie um novo ADR que o substitui e marque o antigo como "Substituída por ADR NNNN".
