# Avaliação de riscos do Escriba

> **Rascunho para o Edwu revisar.** Não é parecer jurídico. Versão 2026-12, escrita em 13/12/2026 e revista em 22/12/2026.

Esta é a avaliação de riscos pedida pelo ECA Digital (Lei 15.211/2025, art. 8, I; Decreto 12.880/2026, art. 47) para um sistema usado por adolescentes. Ela também serve de relatório de impacto à proteção de dados pessoais (LGPD, art. 38), como decidido no ADR 0020. O resumo público fica em `/seguranca-e-riscos/`.

Ela deve ser revista a cada mudança de funcionalidade que afete os alunos (ADR 0020, "Como medir").

## 1. O sistema

O Escriba serve para treinar a redação do ENEM. O professor cria atividades para as turmas, o aluno envia a redação em texto ou PDF, e o professor corrige com marcadores, comentários e as notas das cinco competências.

- **Público:** alunos do ensino médio, com 12 anos ou mais, e seus professores. Toda conta de aluno é tratada como de adolescente (ADR 0020).
- **Sem:**
  - anúncios;
  - compras;
  - recomendações;
  - localização;
  - conteúdo público;
  - perfis;
  - rankings;
  - mensagens entre usuários.
- **Hospedagem:** servidor no Brasil (Amazon Lightsail, São Paulo, ADR 0015). Os emails saem pelo Amazon SES, em São Paulo (ADR 0037). O email de contato é uma conta do Gmail.
- **Ambiente de teste:** a cópia na Vercel usa outros serviços (Vercel, banco Neon e, se configurado, envio pelo Brevo) e é só para dados fictícios; a política de privacidade não o descreve.

## 2. Dados tratados

| Dado | De quem | Para quê | Quem vê |
|---|---|---|---|
| Nome, email, matrícula ou SIAPE, perfil | Todos | Conta e aprovação | A própria pessoa, o administrador e o professor da turma (nome do aluno) |
| Endereço IP e página pedida (log do servidor; IP no limite de envios) | Todos | Segurança e falhas | Quem opera o servidor |
| Aceite dos termos (data e versão) | Todos | Prova do aceite | Administrador (cadastro da conta) |
| Turmas e aprovação de cada entrada | Aluno | Ligar o aluno às turmas | Aluno; cada professor, só a própria turma; o administrador |
| Rascunho da redação | Aluno | Não perder o texto antes do envio | Só o aluno |
| Prazo estendido (só a data, sem motivo) | Aluno | Dar mais tempo | Aluno e professor da turma |
| Avisos no site | Todos | Contar o que mudou | A própria pessoa |
| Redação (texto ou PDF) | Aluno | Correção | Aluno e professor atual da turma; o administrador, só na cópia de um pedido de acesso |
| Correção (notas, marcadores e comentários) | Professor, sobre o aluno | Devolutiva | Professor da turma; o aluno, depois de concluída |
| Denúncia (relato, cópia do conteúdo denunciado; nome e email de quem não tem conta) | Qualquer pessoa | Canal de denúncia e contato | Quem enviou e o administrador |
| Caso de uso abusivo do canal (critério, motivo, sanção, recurso; nome e email de quem não tem conta) | Quem envia ao canal | Cumprir o ECA Digital (ADR 0061) | A própria pessoa (no aviso) e o administrador |
| Trilha de auditoria (só ids) | Todos | Comprovar ações sensíveis | Administrador (tela de auditoria) |

O sistema não coleta data de nascimento, e a auditoria não guarda endereço IP. Os logs do servidor ficam por 6 meses, e as cópias de segurança por até 30 dias (ADR 0037). Os cookies são só os de sessão, de mensagens da tela e de proteção contra CSRF.

## 3. Riscos e mitigações

Escala: B (baixa), M (média), A (alta).

| # | Risco | Prob. | Impacto | Mitigações no sistema | Risco residual |
|---|---|---|---|---|---|
| R1 | Um adulto (o professor) comenta textos de adolescentes de forma ofensiva ou fora da redação | M | A | Professor aprovado pelo administrador (RN15); aluno só na turma com código e aprovação; comentários só na correção, sem chat; auditoria de abertura da redação e de mudança de nota; canal de denúncia com cópia dos comentários e resposta auditada | M |
| R2 | Estranho entra numa turma e vê alunos | B | A | Código de 8 caracteres e aprovação do professor; aluno não vê colegas | B |
| R3 | Vazamento de dados por invasão | B | A | Senhas com Argon2; MFA obrigatório para professor e administrador; HTTPS com HSTS; CSP em modo de bloqueio; autorização em três camadas com matriz testada no CI | B |
| R4 | PDF malicioso | M | M | Sanitização num processo separado, sem rede, com limites; remoção de JavaScript, anexos e ações; PDF servido com `sandbox` | B |
| R5 | Uso compulsivo ou padrões enganosos | B | M | Sem rankings, sequências de dias, notificações de engajamento nem rolagem infinita (ADR 0005) | B |
| R6 | Denúncia falsa ou spam no canal público | M | B | Limite de 5 envios por hora por IP; campo-armadilha para robôs; protocolo e resposta pelo administrador em até 15 dias; regra de uso abusivo com sanções em degraus e recurso (ADR 0061) | B |
| R7 | Responsável sem conta não consegue exercer direitos do aluno | M | M | Canal aberto sem conta para pedir acesso aos dados ou exclusão; resposta por email em até 15 dias (LGPD, art. 19) | B |
| R8 | Denunciante exposto a quem foi denunciado | B | A | A denúncia vai só para o administrador; o professor não vê denúncias nem quem as fez | B |
| R9 | Dados guardados além do necessário | M | M | Exclusão da conta pelo painel: aluno apagado com redações e correções; professor anonimizado; auditoria só com ids; prazos de retenção definidos (denúncias por 5 anos depois de respondidas, auditoria por no mínimo 6 meses) | B (comandos de exclusão prontos; falta agendá-los no deploy) |
| R10 | Alguém se passa pelo aluno ou responsável para receber os dados ou apagar a conta | M | A | Só o administrador atende, depois de reautenticar; a exclusão pede o email da conta; exportação e exclusão ficam na auditoria; a confirmação de identidade é feita fora do sistema: pelo email da conta ou, para o responsável, com o professor da turma (ADR 0037) | M |
| R11 | Imagem de texto motivador leva metadados, como a localização de onde foi tirada | M | M | Só professores enviam imagens; o envio regrava a imagem sem metadados (ADR 0030) | B |
| R12 | Conta aberta em computador compartilhado da escola | M | M | A sessão acaba ao fechar o navegador e, no máximo, em 12 horas, sem "Lembrar de Mim" (ADR 0030); botão "Sair" em todas as telas | B |
| R13 | Outra pessoa lê, na caixa de email, o resultado de um aluno | M | M | O email da correção pronta leva só o nome e o link, que pede login; sem nota, comentário, tema, turma nem professor (ADR 0052) | B |
| R14 | A planilha de notas, com nome e matrícula, circula fora do sistema | M | M | Só o professor da turma baixa; sem email nem texto da redação; aviso na tela; cada download fica na auditoria; fórmulas neutralizadas (ADR 0056); os termos limitam o uso | M |
| R15 | O administrador consulta dados de contas sem necessidade | B | M | MFA; sem acesso a redações nas telas; abrir o cadastro e a auditoria fica registrado (ADR 0048) | B |
| R16 | Sanção injusta tira o aluno das redações | B | A | Só o administrador decide, com critério e motivo; advertência antes da suspensão; 10 dias para recorrer antes de a sanção valer, salvo abuso grave; recurso sem login (ADR 0061) | M (o mesmo administrador julga o recurso) |

## 4. Riscos aceitos e pendências

- **Riscos aceitos nos ADRs 0022, 0023 e 0024**: revistos em `docs/revisao-dos-riscos-aceitos.md` e decididos no ADR 0030.
- **Procedimento de confirmação de identidade** para pedidos de acesso e exclusão (R10): escrito em `docs/procedimento-atendimento-titular.md` (ADR 0039).
- **Logs do servidor**, que guardam endereço IP: 6 meses (ADR 0037). A rotação por tamanho do ADR 0042 não garante esse prazo sozinha; conferir no deploy.
- **Prazo de retenção:** denúncias por 5 anos depois de respondidas (prazo geral de reparação civil); trilha de auditoria, que inclui as entradas na conta, por no mínimo 6 meses (Marco Civil da Internet, art. 15). Os comandos `excluir_denuncias_vencidas`, `expurgar_auditoria`, `expurgar_avisos`, `expurgar_rascunhos` e `expurgar_contas_nao_confirmadas` aplicam os prazos (a auditoria guarda os registros de acesso por 1 ano e os demais eventos por 5 anos); falta agendá-los no deploy, uma vez por dia.
- **Prazo de resposta:** até 15 dias para denúncias e pedidos sobre dados (LGPD, art. 19). A fila do administrador ordena pelo prazo e destaca, em texto, as que vencem em até 5 dias e as vencidas.
- **Controlador dos dados:** o responsável pelo projeto, enquanto o Escriba for projeto pessoal. Se uma escola (como o IFBA) adotar o sistema, ela passa a ser a controladora e o responsável pelo projeto, o operador; esta avaliação deve ser refeita com o jurídico dela (ADR 0020).
- **Uso abusivo do canal de denúncia** (ECA Digital, arts. 32 e 33): a lei pede que se informe o que é abuso e quais as sanções, com recurso. A regra está no ADR 0061 e nos termos de uso. Limites: hoje há um só administrador, que também julga o recurso; a comunicação às autoridades é manual; a conta encerrada de um professor não arquiva as turmas dele; e a análise é manual.
- **Revisão jurídica:** pendente, inclusive das bases legais, da faixa etária indicada no acesso (ECA Digital, art. 8, V) e dos prazos de resposta (LGPD, art. 19).
- **Aferição de idade** pelo contexto escolar: será revista se o guia final da ANPD exigir outro método (ADR 0020).

## 5. Revisões

- 13/12/2026: primeira versão (rascunho), junto com o canal de denúncia e as páginas públicas.
- 13/12/2026: prazos de resposta (15 dias) e de retenção (denúncias por 5 anos; auditoria por no mínimo 6 meses) e o controlador definidos pelo Edwu (ADR 0026). Continua rascunho.
- 13/12/2026: comandos de exclusão das denúncias vencidas e de expurgo da auditoria, e o prazo de 15 dias destacado na fila. Continua rascunho.
- 15/12/2026: atendimento a pedidos de dados, CSP em modo de bloqueio, logs com IP e os riscos R10 a R12. Continua rascunho.
- 25/12/2026: a limpeza de metadados passou a cobrir os PDFs enviados (ADR 0067).
- 15/12/2026: R11 e R12 reduzidos pelo ADR 0030 (imagem sem metadados, sessão de 12 horas). Continua rascunho.
- 22/12/2026: email ao aluno quando a correção fica pronta e o risco R13 (ADR 0052). Continua rascunho.
- 22/12/2026: revisão final dos textos contra o sistema (rascunho automático, avisos, várias turmas, reescrita, emails, planilha, prazo estendido e painel de administração); riscos R14 e R15. Continua rascunho até a revisão jurídica.
- 25/12/2026: matrícula repetida deixa de aparecer na tela de cadastro, conta sem email confirmado passa a ser apagada em 3 dias e o banco de textos ganha cota (ADR 0068). Continua rascunho.
