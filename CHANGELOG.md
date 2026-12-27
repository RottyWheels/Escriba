# Changelog

O que entrou na `main` do Escriba, do mais recente para o mais antigo. O formato segue o
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Ainda não há versões
publicadas, então cada entrada corresponde a um merge na `main`. A história completa, com
os motivos, as revisões e os problemas, está em [`docs/diario.md`](docs/diario.md).

A cada branch nova mesclada na `main`, este arquivo e o diário são atualizados.

## [Não lançado]

### 27/12/2026 — envio de PDF no site de teste

#### Corrigido
- No site de teste, todo PDF enviado era recusado com "Não conseguimos ler este PDF": o
  processo que limpa o arquivo não achava a biblioteca de PDF. Quando esse processo quebra,
  o motivo agora aparece no log do servidor, sem o conteúdo do arquivo.

### 25/12/2026 — ajustes dos painéis e página inicial

#### Alterado
- A página inicial mostra uma redação corrigida, com marcadores e um comentário (ADR 0073).
- Nos painéis, o título é o nome da tela, filtros e abas não parecem mais botões de ação e
  "Corrigir" deixa de competir com "Criar atividade".
- As competências do painel do aluno ficam em azul, com destaque só na mais fraca.

#### Corrigido
- As barras de nota e os filtros dos painéis tinham mudado de aparência com o redesign das
  telas de notas.

### 25/12/2026 — ADRs 0045 e 0065 aceitos

#### Alterado
- As decisões sobre o painel de evolução do aluno (ADR 0045), sem comparação com a turma, e
  sobre a descrição do nível na própria nota (ADR 0065) passam a aceitas.

### 25/12/2026 — aviso no lugar do gráfico e testes de login estáveis

#### Alterado
- Com uma nota só, a evolução do aluno diz que o gráfico aparece a partir da segunda
  redação corrigida; o painel de notas do professor diz o mesmo sobre a segunda atividade.

#### Corrigido
- Testes ponta a ponta que às vezes falhavam no CI com "Código incorreto". A regra de
  login do sistema não mudou.

### 25/12/2026 — tela de escrever redação redesenhada

#### Alterado
- A tela de envio vira uma mesa de escrita: textos motivadores ao lado de uma folha
  pautada, barra fixa com linhas, rascunho e envio, um formato por vez (texto ou PDF),
  dias que faltam para o prazo e botão para esconder o material de apoio.
- Na reescrita, a correção da versão anterior aparece ao lado da folha.
- A evolução do aluno e a da turma ganham um gráfico de linha acima da tabela (ADR 0070).
- Os campos de senha ganham o botão "Mostrar", que exibe e oculta o que foi digitado.
- As telas de notas do aluno e do professor foram redesenhadas: nota principal em
  destaque, gráfico com pontos selecionáveis, competências em blocos, comentários ao lado
  do texto com filtro por tipo de marcação e tabela de alunos com cores, busca e ordenação
  (ADR 0072).

#### Corrigido
- Em "Suas redações", as datas e o link "Ver a correção" não quebram mais no meio.

### 25/12/2026 — criar atividade em passos

#### Alterado
- A atividade nova é criada em três passos: temática, tema e turmas com prazo, com abertura na
  hora ou agendada e prévia de como o aluno vê (ADR 0071).
- Cada tema tem uma temática, e dá para copiar o tema inteiro de uma atividade anterior, sua ou
  de outro professor (depois de aberta).

#### Removido
- A tela "Textos motivadores": os textos são escritos na própria atividade.

### 25/12/2026 — ADR 0069 aceito

#### Alterado
- As decisões sobre planilha, fila de professores, envio trocado, PDF e auditoria (ADR 0069)
  passam a aceitas.

### 25/12/2026 — planilha, fila de professores, correção e PDF

#### Segurança
- A planilha de notas não quebra com caracteres especiais nos nomes, e o cadastro recusa nome que
  comece como fórmula e matrícula com `@` (ADR 0069).
- Professor só entra na fila de aprovação depois de confirmar o email; a lista tem páginas.
- Se o aluno troca o envio enquanto o professor lê, a marcação ou a nota é recusada.
- Do PDF enviado ficam só as ações de navegação dentro do documento.
- O download do PDF tem limite, downloads seguidos contam uma vez na auditoria e os contadores de
  tentativas não são mais descartados cedo.

### 25/12/2026 — ADRs 0067 e 0068 aceitos

#### Alterado
- As decisões de privacidade (ADR 0067) e de proteção do cadastro e cota de textos (ADR 0068)
  passam a aceitas.

### 25/12/2026 — privacidade no navegador, nos arquivos e na auditoria

#### Segurança
- O navegador não guarda as páginas, e ao sair apaga o texto que a aba tinha guardado.
- PDFs e imagens enviados saem sem metadados como autor e local da foto.
- A auditoria passa a registrar a leitura do resultado pelo professor e todas as telas do
  administrador com o cadastro de uma conta.
- A exportação de dados não mostra o tema de atividade que ainda não começou.
- Fora do DEBUG, o `popular_dev` exige uma senha própria e a aplica às contas de exemplo
  (ADR 0067).

### 25/12/2026 — proteção do cadastro e cota de textos

#### Segurança
- A tela de cadastro não diz mais que uma matrícula ou SIAPE já tem conta; a explicação vai por
  email (ADR 0068).
- Conta que não confirma o email em 3 dias é apagada (comando `expurgar_contas_nao_confirmadas`).
- Cada professor tem cota de 200 textos motivadores e 500 MB de imagens.

### 25/12/2026 — limites contra a derrubada do site

#### Segurança
- Tetos para o PDF depois de processado, os marcadores, a imagem, as datas, a cópia na denúncia e a
  comparação de versões; um processo de PDF por vez, com limite de envios e downloads (ADR 0066).
- Atrás do proxy, cada visitante volta a ter o próprio limite de tentativas.
- O endereço das contas excluídas não pode mais ser cadastrado antes por outra pessoa.

### 23/12/2026 — descrição do nível na própria nota

#### Alterado
- Na correção, a descrição de cada nível aparece em uma dica ao passar o mouse, clicar, tocar ou
  focar a nota, no lugar da lista que abria e fechava (ADR 0065).
- O botão "Sem nota" saiu: nada vem marcado, e zero só existe quando o professor escolhe 0.

### 23/12/2026 — revisão dos textos da interface

#### Alterado
- Mensagens de erro e telas vazias dizem o próximo passo.
- Um vocabulário só em todo o site, inclusive nas telas de conta: email, Criar conta,
  verificação em duas etapas e Situação (ADR 0064).
- "Escrever" no lugar de "Enviar" na lista de atividades, "Salvar sem concluir" na correção e
  links para os termos no próprio cadastro.

#### Corrigido
- O leitor de tela anuncia "Remover todas as ocorrências do marcador" (faltava o "do").
- Mensagens da correção deixam de citar campos que não aparecem na tela.

### 23/12/2026 — workflows para a varredura de segurança

#### Adicionado
- `.claude/settings.json` liga os workflows do Claude Code, que a varredura do Claude Security
  exige. Sem mudança no sistema.

### 23/12/2026 — texto mínimo de 14px

#### Alterado
- Nenhum texto do site e dos emails tem menos de 14px, incluindo etiquetas, selos de marcador e
  níveis das notas (ADR 0063).
- O catálogo `/design/` mostra os cinco tipos de marcador usados na correção, as notas, os
  ladrilhos do painel e a tabela em cartões.

### 23/12/2026 — escolhas do modo escuro aprovadas

#### Alterado
- O ADR 0062 registra a aprovação das escolhas feitas na implementação. Sem mudança no sistema.

### 23/12/2026 — modo escuro

#### Adicionado
- O site segue o tema do aparelho, e "Minha conta" permite escolher Automático, Claro ou Escuro
  (ADR 0062). A escolha fica em um cookie, citado na página de privacidade.
- No escuro, a logo do cabeçalho e da página inicial usa a versão clara sobre fundo escuro.

### 23/12/2026 — escolhas da regra de uso abusivo aprovadas

#### Alterado
- O ADR 0061 registra a aprovação das escolhas feitas na implementação. Sem mudança no sistema.

### 23/12/2026 — regra contra o uso abusivo do canal de denúncia

#### Adicionado
- O administrador abre um caso sobre uma denúncia abusiva. A sanção vai de advertência a suspensão
  de 7 dias e encerramento da conta, contando 12 meses, e o abuso grave vai direto aos 30 dias ou ao
  encerramento (ADR 0061).
- A pessoa é avisada por email e no sininho e tem 10 dias para recorrer pelo canal público, no
  assunto novo "Recurso contra uma sanção".
- Os termos, a privacidade e a avaliação de riscos descrevem a regra.

### 23/12/2026 — teto de envio e escolhas dos painéis aprovados

#### Alterado
- O ADR 0060 registra a aprovação do teto de 12 MB por requisição, e o ADR 0059, a das escolhas
  dos painéis feitas na implementação. Sem mudança no sistema.

### 23/12/2026 — limite de tamanho dos envios

#### Adicionado
- Um PDF acima de 10 MB ou uma imagem acima de 5 MB é recusado já na escolha do arquivo, com o
  tamanho e o limite na mensagem.
- Requisições com mais de 12 MB recebem uma página 413 sem serem lidas (ADR 0060).

### 23/12/2026 — página de denúncia e contato

#### Alterado
- O formulário fica numa folha, o assunto é escolhido em cartões com uma explicação curta e o
  quadro "Depois de enviar" mostra o protocolo, quem lê e o prazo de 15 dias. A página ganha as
  abas das páginas sobre o Escriba e, para quem tem conta, um link para as próprias denúncias.

#### Corrigido
- O assunto agora é um grupo com legenda para o leitor de tela.
- Campos com erro, em qualquer formulário, voltam a ter a borda na cor de erro.

### 23/12/2026 — visual das páginas legais

#### Alterado
- Termos, privacidade e "Segurança e riscos" ganham abas entre si, índice "Nesta página" (ao
  lado no computador, acima no celular), o texto numa folha com as seções separadas e os
  rótulos das listas em destaque. O texto não mudou.

### 22/12/2026 — painéis interativos

#### Alterado
- Painéis do administrador, do professor e do aluno redesenhados (ADR 0059): as pendências
  abrem na própria tela, com aprovar e recusar; os atalhos viram cartões com contagem.
- O administrador ganha a busca "Ir para"; o professor, o filtro por turma e o código de
  cada turma; o aluno, a próxima entrega, as redações em abas e o gráfico de notas.

#### Adicionado
- Barra de quantos alunos de cada turma enviaram a última atividade.

### 22/12/2026 — revisão dos textos legais

#### Alterado
- Termos, privacidade, "Segurança e riscos" e a avaliação de riscos passam a descrever o que o
  sistema faz hoje: avisos, rascunho, prazo estendido, emails, planilha de notas, painel de
  administração e o que fica depois de excluir a conta. Os textos seguem como rascunho.

### 22/12/2026 — revisão visual das telas novas

#### Corrigido
- No celular, os cartões das listas deixam de ter um traço sobrando embaixo e crescem quando o
  rótulo ocupa duas linhas.
- No celular, as tabelas de comparação e de notas usam menos espaço nas células, e o rodapé da
  correção ocupa menos altura.
- Caixas de seleção do filtro de notas alinhadas com o rótulo; número de avisos separado do
  texto no menu; cartões do painel sem vão entre o título e os links.
- Aviso da exclusão de campus, largura das ações da conta, botões das opções de confirmar o
  acesso e palavra trocada na comparação de versões com o espaçamento certo.
- A lista de turmas do administrador mostra "Escolha a turma" no lugar de um texto em inglês.

### 22/12/2026 — níveis de desempenho e motivos de nota zero

#### Adicionado
- Na correção, a descrição de cada nível por competência e os motivos de nota zero, com os
  textos da cartilha do Enem 2026 (ADR 0054).
- O professor pode registrar o motivo da nota zero, que zera as cinco competências
  (migração `correcao` 0004).
- No resultado, o aluno vê a descrição do nível recebido ou o motivo da nota zero.

### 22/12/2026 — prazo estendido para um aluno

#### Adicionado
- O professor da turma pode dar a um aluno mais tempo numa atividade, e cancelar a extensão,
  na tela "Prazo por aluno" (migrações `atividades` 0002 e `nucleo` 0019; ADR 0058). O aluno é
  avisado, e o envio, o rascunho e o início da correção passam a seguir o prazo dele.

### 22/12/2026 — notas em planilha

#### Adicionado
- O professor baixa em .xlsx as notas do recorte das telas de notas, com nome e matrícula do
  aluno (ADR 0056). Cada exportação fica na auditoria (migração `nucleo` 0018).
- Dependência `openpyxl`.

#### Alterado
- A política de privacidade cita a planilha.

### 22/12/2026 — filtros em "Redações recebidas"

#### Adicionado
- O professor filtra as redações recebidas também por turma e por situação, vê quantas há e
  navega em páginas de 50, que mantêm os filtros (ADR 0055).

### 22/12/2026 — resumo diário ao professor

#### Adicionado
- Comando `enviar_resumo_diario`: um email por dia a cada professor que recebeu redações novas,
  com as contagens por atividade e turma e o link para as redações, sem nome de aluno
  (migração `redacoes` 0005; ADR 0057).

### 22/12/2026 — reescrita da redação corrigida

#### Adicionado
- Depois da correção, o aluno pode reescrever a redação, quantas vezes houver correção, sem
  prazo (migração `redacoes` 0004; ADR 0051). Cada versão tem a própria correção.
- Tela que compara uma reescrita com a versão anterior: notas, o que mudou no texto e os
  marcadores das duas.

#### Alterado
- Só a primeira versão entra nas médias, na evolução e nas contagens dos painéis.
- O rascunho é apagado quando a correção começa; `expurgar_rascunhos` passa a exigir também
  30 dias sem salvar.

### 22/12/2026 — rascunho automático e contador na redação

#### Adicionado
- Rascunho da redação salvo enquanto o aluno escreve, recuperado ao voltar à tela, com aviso de
  que ainda não foi enviado e opção de descartar (migração `redacoes` 0003; ADR 0050).
- Contador de palavras e estimativa de linhas, com aviso acima das 30 linhas do ENEM.
- Comando `expurgar_rascunhos`, para agendar uma vez por dia no deploy (migração `nucleo` 0017).

#### Alterado
- A política de privacidade cita o rascunho e o prazo de guarda dele.

### 22/12/2026 — aluno em várias turmas

#### Adicionado
- O aluno pode estar em mais de uma turma; cada entrada continua com o código e a aprovação do
  professor daquela turma (ADR 0049). Com mais de uma, cada atividade diz de qual turma é.
- Tela "Turmas do aluno" para o administrador incluir o aluno em outra turma ou retirá-lo de uma.

#### Alterado
- A turma do aluno saiu de `contas_usuario` para a tabela `contas_vinculo_turma`, com os dados
  copiados pelas migrações `contas` 0003 a 0005.

#### Removido
- A troca de turma (pelo aluno, quando a turma era arquivada, e pelo administrador).

### 22/12/2026 — página de erro 500

#### Adicionado
- Página própria para o erro interno (500), em português e no visual das páginas 403 e 404,
  sem menu e sem detalhes do erro (ADR 0053).

### 22/12/2026 — email da correção pronta

#### Adicionado
- O aluno recebe um email quando a correção fica pronta, uma vez por redação, só com o nome e o
  link do resultado (migração `correcao` 0003; ADR 0052).

### 22/12/2026 — fim do /admin/ do Django

#### Adicionado
- Comando `recuperar_administrador`, para o único administrador que perdeu o autenticador e os
  códigos de recuperação (ADR 0048, fase 6).
- Ação "Marcar email como verificado" no cadastro de uma conta, com reautenticação e registro na
  auditoria (migração `nucleo` 0016).

#### Removido
- O `/admin/` do Django: URLs, app `django.contrib.admin` e telas. Trocar ou apagar o email de
  uma conta pelo administrador deixa de existir.

### 22/12/2026 — registros da auditoria

#### Adicionado
- Abrir o cadastro de uma conta fica registrado na trilha de auditoria (evento
  `conta_consultada`, migração `nucleo` 0015; ADR 0048).

#### Alterado
- A tela de auditoria registra só a abertura, e não cada filtro ou mudança de página.

### 22/12/2026 — painel de situação do administrador

#### Adicionado
- Tela `/administracao/situacao/` com contadores sem dados pessoais: professores aguardando
  aprovação, denúncias vencidas ou perto do prazo, professores e administradores sem MFA e a
  última execução de cada expurgo (ADR 0048, fase 5).
- Os comandos de expurgo passam a registrar que rodaram, mesmo sem apagar nada (migração
  `nucleo` 0014).

### 22/12/2026 — redefinição de MFA pelo administrador

#### Adicionado
- Ação "Redefinir MFA" no cadastro de uma conta, para quando a pessoa perde o segundo fator
  (ADR 0048, fase 4). O administrador confirma a própria senha ou código, e a tela pede que
  confirme a pessoa por outro canal. Apaga o autenticador e os códigos de recuperação, encerra
  as sessões da conta, avisa a pessoa por email e grava `mfa_desativado` na auditoria. Ninguém redefine o próprio MFA.

### 22/12/2026 — consulta de professores, turmas e contas

#### Adicionado
- Telas do administrador para consultar professores (`/administracao/professores/todos/`), turmas
  com filtro por campus e arquivadas (`/administracao/turmas/`) e o cadastro de cada conta, com
  perfil, aprovação, turma, situação do MFA e atalhos para as ações que já existem (ADR 0048,
  fase 3). Nenhuma delas mostra redações, atividades ou textos motivadores.

### 22/12/2026 — tela da trilha de auditoria

#### Adicionado
- Tela `/administracao/auditoria/`, só de leitura, para o administrador ler a trilha com filtros
  por evento, período, quem fez e alvo, sem passar pelo `/admin/` do Django (ADR 0048, fase 2).
- Evento de auditoria `auditoria_consultada`, gravado a cada abertura da tela, sem os filtros
  usados (migração `nucleo` 0013).

### 22/12/2026 — gestão de campus pelo administrador

#### Adicionado
- Telas `/administracao/campus/` para o administrador criar, renomear e excluir campus, sem
  passar pelo `/admin/` do Django (ADR 0048, fase 1). Só se exclui campus sem turmas.
- Eventos de auditoria `campus_criado`, `campus_renomeado` e `campus_excluido` (migração
  `nucleo` 0012).

### 22/12/2026 — ADR 0048, painel de administração próprio

#### Adicionado
- ADR 0048: plano do painel de administração do Escriba (campus, auditoria, usuários e
  turmas, redefinição de MFA, situação) e desligamento do `/admin/` do Django, em 6 PRs.

### 22/12/2026 — template nos emails restantes

#### Adicionado
- Template HTML nos emails "Conta já existente" e "Não encontramos sua conta" do allauth.

### 22/12/2026 — template de email

#### Adicionado
- Emails em HTML e texto no estilo do site (papiro, moldura de tinta, símbolo do íbis):
  aviso de decisão sobre o cadastro do professor, confirmação de email e redefinição de
  senha. Os demais emails do allauth continuam em texto simples.
- Variável `SITE_URL` (endereço público, sem barra final) para links e logo dos emails.

### 21/12/2026 — avisos no site (sininho)

#### Adicionado
- Avisos dentro do site, só para quem está logado: link "Avisos" no menu com o número de
  não lidos, lista com "Marcar como lido" e "Marcar todos como lidos". O aluno é avisado
  quando a correção fica pronta ou é reaberta e quando a entrada na turma é aprovada ou
  recusada; o professor, quando chega redação nova, quando há pedido de entrada e quando o
  prazo de uma atividade termina; o administrador, quando há professor aguardando
  aprovação (ADR 0047).
- Comandos `avisar_prazos` (a cada hora) e `expurgar_avisos` (por dia) para agendar no
  deploy. Lidos saem em 30 dias e os demais em 90; os avisos entram no pacote de dados.

### 21/12/2026 — redesign em cartões de relevo

#### Alterado
- Novo visual de todas as telas, só pelo CSS: cartões, fichas, tabelas e listas em relevo
  (borda de tinta, moldura dupla e sombra dura), botões que afundam ao clicar, campos,
  avisos e etiquetas com borda, aba em relevo para a página atual, fio azul sob o cabeçalho e
  grão de papel no fundo. Sem mascote e sem friso colorido no topo (ADR 0046).

### 21/12/2026 — tabelas sem quebra no meio da palavra

#### Corrigido
- Nas tabelas, números e rótulos (Média, Primeira, Última, Variação, 200,0) quebravam letra
  por letra, como em "Sua evolução". As células passam a usar `overflow-wrap: break-word`, a
  primeira coluna tem largura mínima e a coluna de variação não quebra.
- Removida a classe `redacao-trecho`, que não existia no CSS.

### 21/12/2026 — painel de evolução do aluno

#### Adicionado
- Tela `/minha-evolucao/` para o aluno acompanhar as próprias notas: resumo, nota e variação
  de cada redação corrigida e evolução por competência (ADR 0045). Link no menu e no painel.

### 20/12/2026 — dados de teste no ambiente online

#### Adicionado
- `popular_dev` aceita `--permitir-sem-debug`, `--aprovar-professor`, `--criar-turma` e
  `--senha`, para popular a turma de teste da Vercel. Só para o ambiente de teste.

### 20/12/2026 — painel de notas do professor

#### Adicionado
- Painel de notas do professor (ADR 0044): `/painel/notas/` para todas as turmas e
  `/turmas/<id>/notas/` para uma. Mostra média, mediana, maior e menor nota, média por
  competência com a mais fraca destacada, distribuição da nota final, evolução por atividade,
  andamento das correções e, na turma, a tabela de alunos com a tendência. Filtros por
  atividade, período e turmas. Só entram correções concluídas e só das turmas do professor.
  Cada gráfico é uma tabela com barras em SVG, sem JavaScript. Link "Notas" no menu do
  professor, no painel e na página da turma.

### 20/12/2026 — lista de páginas legais

#### Corrigido
- Nas páginas de termos, privacidade e segurança, a lista de links (Termos, Privacidade, Segurança e
  riscos, Denúncia e contato) aparecia com marcadores e desalinhada. Agora é uma linha de links sem
  marcadores.

### 16/12/2026 — criptografia dos PDFs em repouso

#### Adicionado
- ADR 0041: os PDFs e o banco ficam num disco de bloco extra do Lightsail, criptografado por
  padrão, com backup cifrado com age. Sem criptografia por arquivo na aplicação.

### 16/12/2026 — escopo do monitoramento

#### Adicionado
- ADR 0042: o primeiro deploy terá o monitoramento mínimo viável (alarmes, monitor externo, ping
  por rotina, alerta de disco e aviso de denúncia perto do prazo), sem custo. O restante fica para a
  fase 2.

### 16/12/2026 — procedimento de atendimento ao titular

#### Adicionado
- `docs/procedimento-atendimento-titular.md`: como receber, confirmar a identidade (email da conta
  ou professor da turma, no caso do responsável), registrar a justificativa e cumprir o prazo de
  15 dias nos pedidos de acesso, correção e exclusão de dados, com a lista das mudanças pedidas ao
  sistema. Decisões no ADR 0039.

### 16/12/2026 — redações corrigidas nos dados de exemplo

#### Adicionado
- O `popular_dev` cria também uma atividade encerrada com seis redações: três com correção
  publicada (notas, marcadores e comentários), uma com correção em rascunho e duas por
  corrigir (ADR 0038).

### 16/12/2026 — correção sem a lista de marcadores

#### Alterado
- A tela de correção e o resultado do aluno não mostram mais a lista de marcadores. O
  comentário (e, para o professor, o botão de remover) abre pela sigla do marcador no texto ou pela área marcada no PDF (ADR 0043).

### 16/12/2026 — textos legais

#### Alterado
- Termos e privacidade dizem quem é o responsável e o email de contato. A privacidade nomeia a
  Amazon como fornecedora e informa os prazos dos logs, das cópias de segurança e do registro
  de ações, e como um pedido de dados é confirmado (ADR 0037). Os textos continuam rascunho.

### 16/12/2026 — ajustes da crítica de design

#### Adicionado
- Botão "Copiar" no código de entrada da turma.

#### Alterado
- As notas das competências são botões de opção de 0 a 200, com o nome do nível, e a nota
  final fica presa embaixo da tela de correção com os botões de salvar e concluir (ADR 0036).
- Perigo e erro passam a usar vinho, para não se confundirem com o vermelho da marca.
- No celular, os títulos são menores e os cartões de lista mais curtos. Na correção, os dados
  da redação ficam numa faixa. "Excluir turma" vai para o fim da página, a matrícula só aparece
  se foi informada e as siglas dos marcadores ficam um pouco maiores.

### 16/12/2026 — cabeçalho sem o friso

#### Removido
- A faixa decorativa de pigmentos no topo das telas (ADR 0035).

### 16/12/2026 — menu principal

#### Alterado
- A navegação mostra Turmas, Atividades e Redações (professor) ou Atividades e Redações
  (aluno). Painel, Senha, Verificação em duas etapas e Sair vão para "Minha conta", e o logo
  leva ao Painel de quem entrou. "Criar atividade" fica só como botão na lista de atividades
  (ADR 0034).

### 16/12/2026 — textos do cadastro

#### Alterado
- No cadastro, os rótulos perdem os dois-pontos, os campos perdem o placeholder que repetia o
  rótulo e as regras de senha viram uma frase, ligada ao campo por `aria-describedby`.

### 16/12/2026 — responsividade no celular

#### Alterado
- Abaixo de 768 px, a navegação abre por um botão "Menu" e as listagens (redações,
  atividades, turmas, professores pendentes, alunos e denúncias) viram cartões (ADR 0033).
- Em telas de toque, o professor marca o PDF depois de ligar "Marcar área", e as instruções
  de teclado não aparecem.

#### Corrigido
- Arrastar o dedo sobre a página do PDF volta a rolar a tela, na correção e no resultado.
- Link longo em texto motivador, filtro de atividade e campo de arquivo não alargam mais a
  página no celular; o código de entrada da turma não quebra em duas linhas.
- Os links da lista de textos motivadores têm área de toque de 44 px.

### 16/12/2026 — menu de marcadores mais compacto

#### Adicionado
- O comentário de um marcador aparece numa dica ao passar o mouse sobre o trecho marcado
  (ou ao focar o marcador pelo teclado), na correção e no resultado do aluno.

#### Alterado
- Na correção, o formulário "Novo marcador" foi removido: marca-se pelo menu junto da seleção
  ou da área, com o mouse ou pelo teclado, e marcar passa a exigir JavaScript. A lista de
  marcadores passa para a coluna, abaixo da legenda.
- Os botões do menu flutuante mostram só a sigla do tipo, e a tela de correção ganha a
  "Legenda dos marcadores" com o nome de cada sigla (ADR 0032).

### 15/12/2026 — menu flutuante de marcadores

#### Adicionado
- Ao selecionar um trecho (ou arrastar uma área no PDF), um menu junto da seleção deixa
  aplicar o marcador com um clique, com comentário opcional. Alt+M entra no menu, as setas
  trocam de botão e Esc fecha. (ADR 0032).

### 15/12/2026 — "sign in" na tela de cadastro

#### Corrigido
- A tela de cadastro mostrava "sign in" em inglês. A frase do allauth foi retraduzida no
  catálogo do projeto, e o compose de desenvolvimento passa a compilar o catálogo na subida.

### 15/12/2026 — dados de exemplo no ambiente de desenvolvimento

#### Adicionado
- Comando `popular_dev`: cria alunos aprovados numa turma, textos motivadores, uma atividade
  em andamento e uma redação de cada aluno, pelos serviços dos módulos. Só roda com `DEBUG`
  ligado e pode rodar de novo sem duplicar.

### 15/12/2026 — migrações pendentes no ambiente de desenvolvimento

#### Documentação
- O README explica que, depois de um `git pull` com migrações novas, é preciso rodar o
  `migrate` (ou reiniciar o `web`): sem isso, a tela que usa a tabela nova dá erro 500, como
  aconteceu com a fila de denúncias do administrador.

### 14/12/2026 — ajustes no cadastro

#### Corrigido
- Na tela de cadastro, os rádios de aluno e professor, as caixas de seleção e as regras de
  senha ficam alinhados com o design system.

### 13/12/2026 — identidade visual em todas as telas

#### Alterado
- Todas as telas passam a usar o design system "papiro e tinta": cabeçalho com a assinatura
  e o friso, navegação com a página atual marcada, mensagens como avisos, tabelas, fichas,
  listas e cartões, e as telas do allauth com os campos e botões do Escriba. Os padrões novos
  estão no `app.css` e no catálogo `/design/`. Os marcadores seguem pelos tipos de erro.
  Decisões no ADR 0029.

### 13/12/2026 — prazos de guarda e de resposta das denúncias

#### Adicionado
- Comando `excluir_denuncias_vencidas`, que apaga as denúncias respondidas há mais de 5
  anos, e comando `expurgar_auditoria`, que apaga os registros de acesso com mais de 1 ano
  e os demais eventos com mais de 5 anos; os dois com `--dry-run` (ADR 0026).
- A fila de denúncias ordena pelo prazo de 15 dias e destaca, em texto, as que vencem em
  até 5 dias e as vencidas; quem enviou vê o prazo na página da denúncia.

#### Alterado
- O gatilho da auditoria aceita o DELETE do expurgo, só de eventos com mais de 183 dias;
  UPDATE continua recusado.

### 13/12/2026 — testes ponta a ponta com acessibilidade

#### Adicionado
- Cinco testes E2E com Playwright e axe-core (WCAG 2.1 A e AA), em `e2e/`, com o serviço
  `e2e` do compose (perfil `e2e`) e um job próprio no CI (ADR 0016).

#### Corrigido
- O rótulo "Comentário geral" da tela de correção apontava para o comentário do marcador.
- O 404 passa a usar o layout do Escriba, em português.

### 13/12/2026 — prazos do canal de denúncia e README

#### Alterado
- Privacidade, termos, segurança e riscos e a avaliação de riscos passam a trazer o prazo de
  resposta (15 dias), a retenção (denúncias por 5 anos; auditoria por no mínimo 6 meses) e o
  controlador dos dados. Continuam como rascunho (ADR 0026).
- README atualizado com os módulos prontos, o catálogo de mensagens, o Vitest e a documentação.

### 13/12/2026 — canal de denúncia e páginas públicas

#### Adicionado
- Módulo `denuncias` (tabela `nucleo_denuncia`): formulário público de denúncia e contato,
  com protocolo, também para quem não tem conta (RF36 e ADR 0020).
- Denúncia da correção a partir do resultado, com uma cópia dos comentários.
- Fila do administrador com filtro por status, "em análise" e resposta enviada por email.
- Página "Suas denúncias e pedidos" para quem tem conta.
- Eventos de auditoria `denuncia_registrada` e `denuncia_respondida`.
- Páginas públicas `/privacidade/` e `/seguranca-e-riscos/`, com links no rodapé (RF37).
- Rascunho da avaliação de riscos em `docs/avaliacao-de-riscos.md`.

#### Alterado
- `/termos/` passa a tratar só dos termos de uso; a privacidade ganhou página própria.
  Os três textos estão marcados como rascunho.

### 13/12/2026 — mensagens com o i18n do Django

#### Adicionado
- Catálogo de mensagens `src/escriba/locale/pt_BR` gerado por `scripts/mensagens.sh`; o CI
  confere se ele está em dia e compila o `.mo`, que a imagem de produção já leva pronto.
- Código estável em cada erro de regra (`ErroDeRegra(..., codigo="prazo_encerrado")`) e
  `code` nos erros de validação.
- Testes de varredura do i18n: erro sem código, texto sem gettext, texto solto nos
  templates e frase escrita no JavaScript.

#### Alterado
- Mensagens, rótulos, dicas e nomes dos modelos passam pelo gettext, e os templates usam
  `{% translate %}` (ADR 0025).
- O aviso de falha do PDF e o anúncio das ocorrências vêm do servidor em `data-*`, já
  traduzidos.
- Os testes de serviço conferem o código do erro, não o texto.

### 13/12/2026 — módulo de correção

#### Adicionado
- Módulo `correcao`: tela de correção com o texto ou as páginas do PDF, marcadores por
  trecho ou área com comentário, destaque das ocorrências da palavra selecionada, notas
  das cinco competências com a soma ao vivo, rascunho, conclusão e reabertura (RF20 a
  RF27 e RF32).
- Resultado para o aluno depois da conclusão, com notas, comentários e marcadores, e o
  PDF com as áreas desenhadas para redações em PDF (RF28, RF29 e RF33).
- Tabelas `correcao_correcao`, `correcao_marcador` e `correcao_marcador_tipo`, com as notas
  validadas e a nota final calculada pelo banco.
- Evento de auditoria `nota_alterada`.
- PDF.js 6.5.438 baixado e conferido pelo SHA-512, servido pelo próprio sistema.
- Vitest 5.1.2 no job `frontend` do CI.
- 7 rotas novas na matriz de autorização.

#### Alterado
- A correção só começa depois do prazo da atividade (RN10); antes, a página da redação
  mostra "Correção disponível após o prazo".

#### Documentação
- ADR 0024 com as decisões do módulo de correção e revisões nos ADRs 0007, 0011, 0013,
  0016, 0017 e 0018.
- Revisões nos ADRs 0023 e 0024: correção só depois do prazo.

### 12/12/2026 — módulo de redações

#### Adicionado
- Módulo `redacoes`: envio da redação em texto ou PDF, edição dentro do prazo, lista de
  redações do aluno com status e lista do professor filtrável por atividade (RF15 a RF19
  e RF31).
- PDFs limpos pelo pikepdf 10.18 num processo separado, com tempo, CPU e memória limitados
  e sem rasterizar; servidos só para download, com nome genérico.
- Tabela `redacoes_redacao` com CHECKs e o gatilho que congela o conteúdo quando a
  correção começa (RS02).
- Eventos de auditoria `redacao_acessada` e `redacao_pdf_acessado`.
- Gancho de exclusão: a conta do aluno leva as redações e os PDFs.
- 6 rotas novas na matriz de autorização.

#### Alterado
- A lista de atividades do aluno (`/minhas-atividades/`) passou para o módulo de redações.
- Turma com redações não pode ser excluída, só arquivada.

#### Documentação
- ADR 0023 com as decisões do módulo de redações e revisões nos ADRs 0007, 0011, 0017 e
  0018.

### 12/12/2026 — decisões de implementação nos ADRs

#### Documentação
- ADR 0022: decisões de implementação de contas, turmas e atividades aprovadas pelo Edwu
  (limites, regras de acesso, eventos de auditoria, infraestrutura, design system), com os
  riscos aceitos e o que fica para depois.
- Revisões nos ADRs 0007 (eventos de auditoria), 0012 (telas próprias de administração),
  0013 (design system), 0017 (autenticação), 0018 (aprovação das decisões de atividades,
  contas e turmas) e 0021 (detalhes da troca de nome).

### 12/12/2026 — PR #6: módulo de atividades

#### Adicionado
- Módulo `atividades`: banco pessoal de textos motivadores do professor (texto e imagem),
  atividades por turma com início e prazo, telas do professor e do aluno, atalhos
  "Atividades" e "Criar atividade" (RF07 a RF14 e RF34).
- Quatro tabelas do ADR 0018 com CHECKs e ordem dos textos com UNIQUE adiável.
- Imagens validadas pelos bytes (PNG, JPEG ou WebP, até 5 MB), com descrição obrigatória,
  guardadas fora da pasta pública.
- Evento de auditoria `atividade_prazo_alterado`.
- `contas.servicos` expõe perfil, turma e o `PoliticaMixin` para os outros módulos.
- 12 rotas novas na matriz de autorização; teste da exclusão de conta com atividades.

#### Documentação
- Decisões do módulo de atividades registradas nas revisões do ADR 0018.

### 12/12/2026 — PR #5: PostgreSQL 18 de volta

#### Corrigido
- O compose de desenvolvimento volta para `postgres:18-trixie`, desfazendo o bump
  automático do PR #3 (ADR 0014).

#### Alterado
- O Dependabot ignora versões major do PostgreSQL e versões major e minor do Python (3.13).

### 12/12/2026 — PR #4 (desfeito)

- Aberto a partir da branch errada: levou o módulo de atividades com o título da correção
  do PostgreSQL. A `main` voltou ao commit anterior e o conteúdo entrou certo pelos PRs
  #5 e #6.

### 12/12/2026 — PRs #2 e #3 do Dependabot

#### Alterado
- Limite de versão do `uv-build` ampliado (PR #2).
- Compose de desenvolvimento no PostgreSQL 19 (PR #3), desfeito no PR #5.

### 12/12/2026 — PR #1: fundação, contas e turmas, design system e nome Escriba

#### Adicionado
- Esqueleto do projeto: uv, Python 3.13, Django 6.1, settings por ambiente (dev, test,
  prod), monólito modular em `src/escriba/` com contratos do import-linter.
- Usuário customizado com login por email.
- Página inicial, healthcheck e template base acessível.
- Build do Tailwind CSS 4 com o CLI standalone (sem Node), com SHA-256 fixado.
- Docker: Dockerfile com alvos de desenvolvimento e produção; Docker Compose com
  PostgreSQL 18, aplicação e Tailwind com recarga automática.
- CI no GitHub Actions (testes contra PostgreSQL, ruff, import-linter, build das imagens,
  busca de segredos com gitleaks), Dependabot e ganchos de pre-commit.
- README e SECURITY.md.
- Módulo `contas`: cadastro de aluno e professor, login por email com verificação, MFA
  obrigatório (TOTP) para professor e administrador com django-allauth, aprovação de
  professores, campus e turmas, entrada na turma por código com aprovação do professor,
  troca de turma, exclusão de conta pela LGPD, comando `criar_administrador`.
- Trilha de auditoria imutável e ganchos de exclusão no núcleo.
- Matriz de autorização perfil × view e varredura de `|safe`, `mark_safe` e
  `csrf_exempt`, com teste de CSRF nos formulários.
- Design system Escriba: tokens, fontes Atkinson Hyperlegible Next e Literata,
  componentes como partials do Django, catálogo em `/design/` (só em desenvolvimento).
- Logo, favicon e nome no cabeçalho.
- Limite de tentativas de login com cache no PostgreSQL.

#### Alterado
- O sistema passa a se chamar Escriba, inclusive no pacote Python (ADR 0021).

#### Corrigido
- O middleware do MFA passa a exigir o TOTP, e não só códigos de recuperação.
- O compose de desenvolvimento não publica mais a porta do PostgreSQL (conflito no
  Windows).

#### Documentação
- ADR 0020: conformidade com o ECA Digital.
- ADR 0021: nome Escriba.
- Revisões: ADRs 0003, 0004, 0010 e 0011 sem o prazo do TCC; login por email (0017 e
  0018); Python 3.13 (0016 e 0019); regras do modelo de dados (0018); ECA Digital
  (0005, 0006, 0007, 0017 e 0018); novos eventos de auditoria (0007); cache, matrícula e
  código da turma (0017, 0018 e 0020).

### 12/12/2026 — Decisões de arquitetura (push direto na `main`)

#### Documentação
- ADRs 0001 a 0010: as dez características arquiteturais, com índice.
- ADR 0011: monólito modular.
- ADR 0012: Django como backend.
- ADR 0013: frontend com templates do Django, HTMX, Alpine.js, PDF.js e Tailwind CSS 4,
  com revisão de CSP.
- ADR 0014: PostgreSQL 18.
- ADR 0015: hospedagem no Amazon Lightsail em São Paulo.
- ADR 0016: testes e CI.
- ADR 0017: autenticação e autorização.
- ADR 0018: modelo de dados.
- ADR 0019: estrutura do repositório e deploy.
- Licença MIT.
