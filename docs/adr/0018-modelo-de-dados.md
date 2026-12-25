# ADR 0018: Modelo de dados com 12 tabelas e regras no banco

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Dados
- **Decisões relacionadas:** ADR 0002, 0005, 0006, 0007, 0011, 0012, 0014, 0017

## Contexto

A integridade de dados é a segunda característica motora (ADR 0002). No sistema antigo, o reenvio apagava a correção, apagar um texto motivador apagava todos, e a marcação era um retrato do DOM ligado 1:1 à redação. O novo sistema é um monólito modular (ADR 0011) em Django 6.1 (ADR 0012) sobre PostgreSQL 18 (ADR 0014), com marcadores sobre texto e sobre PDF (RF31 a RF33). A primeira proposta tinha 16 tabelas, histórico de envios e várias FKs compostas. A revisão concluiu que cerca de um terço dessa complexidade não se paga num projeto pessoal, e que o Django 6.1 não cria FK composta (cada uma viraria `RunSQL` que o `makemigrations` não enxerga).

## Decisão

**Critério:** o que o Django declara no modelo (`CheckConstraint`, `UniqueConstraint`, `GeneratedField`, `OneToOneField`) fica no banco; regra que olha outra linha fica no serviço, com teste; gatilho só para imutabilidade.

**Tabelas (12), por módulo**

| Módulo | Tabelas |
| --- | --- |
| `nucleo` (abaixo de todos) | `nucleo_evento_auditoria` |
| `contas` | `contas_campus`, `contas_turma`, `contas_usuario` |
| `atividades` | `atividades_texto_motivador`, `atividades_atividade`, `atividades_atividade_turma`, `atividades_atividade_texto_motivador` |
| `redacoes` | `redacoes_redacao` |
| `correcao` | `correcao_correcao`, `correcao_marcador`, `correcao_marcador_tipo` |

O app `nucleo` guarda a auditoria e o registro de ganchos de exclusão, ao lado da autorização transversal.

**Convenções:** tabelas `<app>_<entidade>` no singular, PK `bigint` identity, `criado_em` e `atualizado_em` em `timestamptz`, texto puro no conteúdo e nos comentários (escape na exibição), CHECK com texto em vez de ENUM.

**Usuário**

- Um só modelo de usuário com `perfil` (aluno, professor, administrador), sem tabelas por papel e sem `Group`.
- `AbstractBaseUser` sem `PermissionsMixin`, com `USERNAME_FIELD = 'email'` (ADR 0017); o admin do Django usa `is_staff`, com `CHECK (NOT is_staff OR perfil = 'administrador')`.
- Email obrigatório para todos os perfis, com `UNIQUE (lower(email))`.
- Matrícula global, normalizada (sem espaços, em maiúsculas) antes do UNIQUE; para professor e administrador aceita SIAPE.
- `aceitou_termos_em` acompanhado de `versao_termos`.
- O aluno pertence a uma turma por uma coluna `turma_id`.

**Atividades**

- `inicio_em` e `prazo_em`, com `CHECK (inicio_em < prazo_em)`.
- Texto motivador com os metadados da imagem como colunas do próprio texto (CHECK de "todas ou nenhuma"); ordem dos textos numa atividade por UNIQUE adiável.

**Redações**

- A redação guarda o envio atual: `formato`, `texto`, colunas do PDF, `enviado_em`, `hash_conteudo`, `primeiro_envio_em`. Não há histórico de versões; o envio novo substitui o anterior, e o PDF antigo é apagado após o commit.
- `CHECK (char_length(texto) <= 20000)` e CHECK de exclusividade entre texto e PDF.
- `turma_id` gravado no primeiro envio e imutável, para que o acesso do professor não mude quando o aluno troca de turma.
- `UNIQUE (aluno_id, atividade_id)`.
- O envio é validado no serviço `enviar()`, com `select_for_update()` na linha e a condição `inicio_em <= now() < prazo_em`.
- Status `aguardando → em_correcao → concluida`. Um gatilho recusa `UPDATE` do conteúdo quando o status não é `aguardando`.
- `redacoes` expõe `pode_corrigir(redacao)`, para que `correcao` não importe `atividades`.

**Correção**

- `correcao_correcao` ligada à redação por `OneToOneField` (RN11), com `on_delete` em cascata.
- Cinco notas `nota_c1` a `nota_c5` com `CHECK (... IN (0, 40, 80, 120, 160, 200))` e `nota_final` como `GeneratedField`.
- `correcao_marcador` numa tabela só para texto e PDF. A geometria é exclusiva e completa por `num_nonnulls`: em texto, offsets `[inicio, fim)` em code points sobre o texto normalizado em NFC; em PDF, página a partir de 1 e retângulo normalizado entre 0 e 1. Cascata a partir da correção.
- Repetição é um marcador do tipo `repeticao`, uma linha por ocorrência, ligadas por um `grupo` uuid.
- `correcao_marcador_tipo` como tabela (não enum), semeada com ortografia, gramática e repetição, com `cor` e uma coluna `estilo` não cromática e única (sublinhado ondulado, sublinhado duplo, caixa…) para o RNF12.

**Auditoria**

- Uma trilha só, em `nucleo_evento_auditoria`, imutável por gatilho, com referência polimórfica sem FK. Guarda só ids: nem `ip` nem valores de notas.

**Exclusão de conta (LGPD)**

- Imediata e auditada, sem tabela de pedidos. A redação é apagada e a correção e os marcadores caem em cascata, sem que um módulo precise conhecer o de cima.
- Professor também pode pedir: a conta é anonimizada e turmas, atividades e correções ficam com o autor anonimizado.

**O que ficou de fora:** histórico de versões, FKs compostas, `formato` replicado em correção e marcador, `professor_id` denormalizado, gatilhos de envio e de transição, papel separado com `REVOKE` (entra junto com o RDS) e índices além de UNIQUE e FK (criados quando o `EXPLAIN` pedir).

## Consequências

**Positivas**

- As regras centrais (uma correção por redação, notas válidas, marcador com geometria coerente, conteúdo congelado na correção) são garantidas pelo banco.
- As fronteiras entre módulos ficam limpas: nenhuma dependência para cima, compatível com o import-linter.
- Só dois gatilhos para manter, e o resto é declarado no modelo do Django.
- Sem PDFs antigos guardados, o que atende à minimização da LGPD.

**Negativas**

- Regras como RN12, RN13 e o prazo de envio dependem do serviço e dos testes, não do banco.
- Sem histórico de envios, não dá para ver o que o aluno enviou antes do último envio.
- Os dois gatilhos são SQL fora do ORM e precisam de testes próprios.

## Regras de negócio decididas

As sete perguntas da revisão foram respondidas pelo Edwu em 2026-12-12, aprovando as recomendações:

1. Nota de aluno excluído: segue a LGPD (art. 16 e art. 18, VI): a conta, as redações, as correções e as notas são apagadas; a auditoria guarda só ids, sem dados pessoais nem valores de nota.
2. Texto motivador em uso: editável até alguma atividade que o usa começar; depois, somente leitura, com opção de duplicar.
3. Prazo publicado: pode mudar, auditado e nunca para antes de agora.
4. Turma que troca de professor: o autor das atividades e correções não muda; o acesso segue o professor atual da turma gravada na redação.
5. PDFs antigos: não existem, porque o envio novo substitui o anterior.
6. Matrícula: global e normalizada.
7. Aluno trocar de turma: entra no escopo agora; o aluno escolhe a turma nova quando a atual for arquivada, fora disso só o administrador muda, e a auditoria registra `aluno_turma_alterada`.

## Como medir (fitness functions)

- Testes de cada `CheckConstraint` e `UniqueConstraint` e dos dois gatilhos (ADR 0016).
- `makemigrations --check` não encontra mudanças pendentes no CI.
- Os contratos do import-linter passam, sem dependência de `correcao` para `atividades`.
- O teste de exclusão de conta não deixa linhas nem arquivos órfãos.

## Referências

- Documento do modelo de dados (com revisão): https://claude.ai/artifact/Rk4YDUX48iciMh19GZFUWa
- Django 6.1, notas de versão: https://docs.djangoproject.com/en/6.1/releases/6.1/
- Django, constraints: https://docs.djangoproject.com/en/6.1/ref/models/constraints/

## Revisões

- 2026-12-12: o login passou a ser por email (decisão do Edwu, ADR 0017): `USERNAME_FIELD = 'email'` e email obrigatório e único para todos, em vez de login por matrícula. As 7 respostas da seção Pendências continuam sem confirmação.
- 2026-12-12: as sete perguntas da revisão foram decididas pelo Edwu, todas conforme a recomendação; a da nota de aluno excluído tem como base a LGPD. A seção Pendências virou "Regras de negócio decididas".
- 2026-12-12: com o ADR 0020 (ECA Digital), a entrada do aluno na turma passa a ser aprovada pelo professor (decisão do Edwu). `contas_usuario` ganha `turma_aprovada_em` (`timestamptz`, nulo enquanto a entrada está pendente), com `CHECK (turma_aprovada_em IS NULL OR turma_id IS NOT NULL)`; a recusa volta `turma_id` para nulo. A regra 7 continua, mas a turma nova também precisa de aprovação. O canal de denúncia ganha uma tabela `nucleo_denuncia` (quem envia, email de contato quando não tem conta, referência polimórfica opcional ao conteúdo, texto, status, resposta e datas), o que leva o modelo a 13 tabelas.
- 2026-12-12: o aluno pede entrada na turma digitando um código de 8 caracteres que o professor repassa (coluna `contas_turma.codigo`, única), e não escolhendo a turma numa lista; a entrada continua dependendo da aprovação do professor. Substitui a escolha da turma numa lista (decisão do Edwu).
- 2026-12-12: implementação do módulo de atividades. Decisões tomadas pelo caminho mais simples, sem mudar as regras decididas: (a) o administrador não vê atividades nem textos motivadores (escopo vazio, 403 nas telas, fora do `/admin/`); (b) só o autor edita a atividade (RN13); o professor atual da turma, se for outro, só lê (regra 4); (c) depois do início, só o prazo e os textos motivadores mudam; tema, início e turmas ficam fixos; atividade encerrada pode ganhar prazo novo, sempre depois de agora, com o evento `atividade_prazo_alterado` (só ids); (d) o aluno só vê a atividade a partir do início; (e) a atividade não é excluída pela tela, e o texto motivador só é excluído se nenhuma atividade o usa (`PROTECT`); (f) a atividade usa só textos do banco do próprio professor; texto de outro entra pela cópia ("duplicar"); (g) a ordem dos textos é a posição que o professor digita para cada um; (h) a imagem exige descrição (texto alternativo), tem até 5 MB e fica em `MEDIA_ROOT/textos_motivadores/<uuid>.<ext>`; (i) nenhum gancho de exclusão é preciso: o aluno não é dono de nada em atividades e o professor é anonimizado, não apagado.
- 2026-12-13: as decisões (a) a (i) do módulo de atividades, registradas acima sem aprovação, foram aprovadas pelo Edwu como estão. Também foram aprovadas as regras de contas e turmas e os tamanhos de campo que não estavam escritos (exclusão só de turma sem alunos, arquivamento que recusa pedidos pendentes, código fixo, anonimização do professor, texto motivador com até 20.000 caracteres, entre outras). A lista completa está no ADR 0022.
- 2026-12-13: decisões da tabela de redações aprovadas pelo Edwu (ADR 0023): FKs de aluno, atividade e turma em `PROTECT` (a conta do aluno sai pelo gancho, e turma com redações só é arquivada); texto nulo no envio em PDF; CHECKs a mais de formato, status, `primeiro_envio_em <= enviado_em`, `pdf_paginas >= 1` e hash com 64 hexadecimais; o gatilho do conteúdo congelado também torna aluno, atividade, turma e primeiro envio imutáveis, sem criar um terceiro gatilho; texto guardado em NFC, com `\n` e sem espaços nas pontas; `pode_corrigir` não olha prazo nem status.
- 2026-12-13: decisões das tabelas da correção aprovadas pelo Edwu (ADR 0024): os tipos semeados são ortografia, gramática, repetição, estrutura e argumentação, cada um com sigla, cor e estilo próprios; `correcao_correcao` guarda o professor que corrigiu (`PROTECT`, anonimizado na exclusão da conta); no rascunho as notas podem ser nulas, `nota_final` fica nula até as cinco existirem, e um CHECK exige as cinco para gravar `concluida_em`; a repetição marca as ocorrências da palavra inteira, sem diferenciar maiúsculas, e remover uma remove o grupo.
- 2026-12-13: a tabela `nucleo_denuncia` fica no módulo `denuncias`, mantendo o nome. Ela tem protocolo, assunto, status (`aberta`, `em_analise`, `respondida`), autor em `SET_NULL`, nome e email só sem conta, alvo polimórfico com cópia do conteúdo e CHECKs de consistência (decisão do Edwu, ADR 0026).
- 2026-12-13: a trilha de auditoria aceita um único tipo de DELETE, o do expurgo (decisão do Edwu, ADR 0028): a migração `nucleo/0008` faz o gatilho deixar passar o DELETE só com a marca `escriba.expurgo_auditoria` ligada na transação e só de eventos com mais de 183 dias. UPDATE continua sempre recusado. Os tipos de evento ganham `auditoria_expurgada` e `denuncias_excluidas`, só com a quantidade.
- 2026-12-22: o aluno pode estar em várias turmas (ADR 0049): a coluna `turma_id` e `turma_aprovada_em` de `contas_usuario` deram lugar à tabela `contas_vinculo_turma`, e a regra 7 (trocar de turma) deixa de valer.
- 2026-12-25: o ADR 0071 (proposto) substitui o banco de textos motivadores: os textos passam a ser escritos na atividade, o registro não é alterado (regra decidida 2), professores aprovados leem os textos das atividades já abertas e a ordem não é mais digitada (decisões (e), (f) e (g) de 12/12).
