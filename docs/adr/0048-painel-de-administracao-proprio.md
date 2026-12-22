# ADR 0048: Painel de administração próprio, sem o /admin/ do Django

- **Status:** Aceita (as 9 recomendações foram aprovadas pelo Edwu em 22/12/2026)
- **Data:** 2026-12-22
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0007, 0012, 0017, 0018, 0022, 0042

## Contexto

O administrador ainda depende do `/admin/` do Django para quatro coisas: criar, renomear e excluir campus; ler a trilha de auditoria (só filtro por tipo e busca por id exato, sem datas nem nomes); consultar usuários e turmas; e redefinir o MFA de alguém. Aprovar professores, trocar turma de aluno, denúncias e atendimento ao titular já têm telas próprias (ADR 0022, 0026, 0039). O criador do administrador é o comando `criar_administrador`.

O pedido foi poder fazer isso no próprio Escriba. "Criação de campos" foi entendida como criar e gerenciar os cadastros que hoje só existem no `/admin/`, principalmente o campus; campos personalizados em formulários ficam fora deste ADR.

## Decisão

1. **Campos = cadastros.** O escopo é o campus e as consultas do administrador, não campos personalizados em formulários.
2. **Campus:** criar, renomear e excluir em `/administracao/campus/`. Só se exclui campus sem turmas. Eventos novos na auditoria: `campus_criado`, `campus_renomeado` e `campus_excluido`.
3. **Auditoria:** tela `/administracao/auditoria/`, só leitura, com filtro por tipo, período, ator e alvo, paginada. A tela resolve nome ou email na hora e mostra "conta excluída" quando a conta foi anonimizada.
4. **Abrir a trilha gera evento** (o administrador também é auditável), sem guardar os filtros usados.
5. **Sem exportação da auditoria em CSV** por enquanto: traz dados pessoais e pede regra de retenção.
6. **Usuários e turmas:** lista de professores e de turmas (filtro por campus e arquivadas) e detalhe da conta com perfil, aprovação, turma, MFA ativo ou não e as ações que já existem. Sem dados de redação, atividade ou texto motivador (ADR 0017, 0018 e 0022).
7. **Redefinir MFA:** ação própria, com confirmação, que apaga o autenticador e grava `mfa_desativado` com o administrador como ator. Continua exigindo confirmar a pessoa por outro canal.
8. **Painel de situação:** contadores sem dados pessoais (professores pendentes, denúncias perto do prazo, professores e administradores sem MFA, data do último expurgo de auditoria, de denúncias e de avisos).
9. **Administrador só pelo comando** `criar_administrador`; não há tela para criar administrador.
10. **Sem editor de parâmetros no banco** (retenção, contato legal, versão dos termos): ficam em configuração e ADR.
11. **Onde ficam:** dentro da app `contas`, usando a interface pública de `nucleo` para ler a auditoria, sem mudar o contrato do import-linter (`nucleo` não importa `contas`).
12. **Desligar o `/admin/`** (URLs, `django.contrib.admin`, `secure_admin_login` e os `ModelAdmin`) depois de campus, auditoria, usuários e turmas e MFA estarem na `main`.

**Ordem (um PR cada):** campus; auditoria; usuários e turmas; redefinir MFA; painel de situação; desligar o `/admin/`.

## Consequências

- Menos superfície de ataque no fim, e toda ação do administrador passa pelas políticas e pela auditoria do Escriba.
- Eventos novos exigem migração do CHECK dos tipos de auditoria.
- A tela de auditoria mostra nomes: fica restrita ao administrador, com MFA, e só para leitura.
- O ADR 0012 (Django admin para aprovação) e o ADR 0022 (admin só para consulta e campus) ficam superados nesse ponto.

## Alternativas consideradas

- **Nova app `administracao` acima de `contas`:** pede mudar o contrato do import-linter sem ganho agora.
- **Manter o `/admin/` só para campus:** deixa duas formas de administrar e um login a mais para proteger.
- **Editor de parâmetros no banco:** mudar retenção é decisão registrada em ADR, não um clique.

## Revisões

- 2026-12-22: escolhas da redefinição de MFA aprovadas pelo Edwu (fase 4): saem o autenticador
  e os códigos de recuperação, e as sessões abertas da conta são encerradas; o administrador se
  reautentica antes (ADR 0017) e nunca redefine o próprio MFA (quem faz é outro administrador); a
  pessoa recebe um email avisando da redefinição.
- 2026-12-22: para o painel de situação (fase 5), o Edwu escolheu registrar toda execução dos
  expurgos, mesmo sem apagar nada, numa tabela própria do `nucleo`, fora da auditoria.
- 2026-12-22: registros da auditoria, aprovados pelo Edwu. No item 4, só a abertura da tela
  gera evento; filtrar e mudar de página não geram (um link direto a um filtro conta como
  abertura se a sessão ainda não tiver registro). No item 6, abrir o cadastro de uma conta
  passa a gerar o evento `conta_consultada`, com o administrador como ator e a conta como alvo.
- 2026-12-22: as outras escolhas da consulta de usuários e turmas (fase 3) ficam como estão,
  aprovadas pelo Edwu: o filtro por campus e arquivadas vale só para turmas (professores têm
  busca); o código de entrada da turma não aparece para o administrador; contas excluídas saem
  da lista de professores.
- 2026-12-22: antes de desligar o `/admin/` (fase 6), o Edwu aprovou duas peças que não estavam
  na decisão. O comando `recuperar_administrador` apaga, pelo servidor, o MFA de um
  administrador que perdeu o autenticador e os códigos (na tela ninguém redefine o próprio
  MFA); ele encerra as sessões, avisa por email e grava `mfa_desativado` sem ator. A ação
  "marcar email como verificado", no cadastro da conta, cobre o que só o `/admin/` fazia com
  emails quando a confirmação não chega; pede reautenticação, vale só para o email do cadastro
  e grava `email_verificado`. Trocar ou apagar endereço pelo administrador deixa de existir.
  A coluna `is_staff` e o CHECK dela ficam no banco, sem uso.
