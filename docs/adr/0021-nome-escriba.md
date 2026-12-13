# ADR 0021: O sistema passa a se chamar Escriba

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Identidade e repositório
- **Decisões relacionadas:** ADR 0005, 0019

## Contexto

O nome RedaWrite vem do sistema apresentado no TCC de 2023. A reformulação ganhou uma identidade visual própria (o design system Escriba, com o íbis de Thoth e a tinta vermelha dos escribas), e o nome antigo misturava português e inglês. O projeto ainda não foi publicado, então a troca não afeta usuários.

## Decisão

- O sistema se chama **Escriba** em todos os textos visíveis, nos emails (remetente e assunto) e no emissor do TOTP.
- O pacote Python passa de `src/redawrite/` para `src/escriba/` (o ADR 0019 citava o nome antigo), com o projeto `escriba` no `pyproject.toml`, `DJANGO_SETTINGS_MODULE=escriba.config.settings.*`, os contratos do import-linter e o CI.
- O Docker Compose de desenvolvimento passa a se chamar `escriba-dev`, com imagem `escriba-dev` e banco, usuário e senha padrão `escriba`.
- Os `app_label` dos módulos (`nucleo`, `contas`, `atividades`, `redacoes`, `correcao`) e os nomes das tabelas não mudam: as migrações continuam válidas.
- Os ADRs 0001 a 0020 não são reescritos; onde dizem RedaWrite, leia-se Escriba.

## Consequências

**Positivas**

- Um nome só, em português, igual ao da identidade visual.
- Nenhuma migração nova: tabelas e `app_label` ficam iguais.

**Negativas**

- Quem já rodava o ambiente de desenvolvimento ganha um projeto Compose novo, com volume novo e vazio. O volume antigo (`redawrite-dev_db-dados`) fica guardado até ser apagado à mão.
- O nome do repositório no GitHub continua o antigo até ser renomeado lá.

## Revisões

- 2026-12-13: os detalhes deste ADR, escritos durante a troca de nome, foram aprovados pelo Edwu como estão: pacote `src/escriba/`, compose e imagem `escriba-dev`, banco, usuário e senha padrão `escriba` e emissor do TOTP "Escriba" (ADR 0022). O repositório no GitHub já foi renomeado para `RottyWheels/Escriba`.
