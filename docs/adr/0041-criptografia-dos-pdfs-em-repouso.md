# ADR 0041: Criptografia dos PDFs em repouso

- **Status:** Aceita (aprovada pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Segurança e infraestrutura
- **Decisões relacionadas:** ADR 0001, 0006, 0009, 0015, 0019, 0023, 0037, 0040, 0042

## Contexto

As redações em PDF ficam em `MEDIA_ROOT`, gravadas pelo `FileSystemStorage` do Django, e entram na avaliação de riscos como dado de alunos, alguns menores de idade (ADR 0006). O ADR 0015 manda guardar os PDFs num volume fora da pasta pública, e o ADR 0037 fixou o backup em até 30 dias. Faltava decidir como esses arquivos ficam protegidos em repouso no Lightsail de São Paulo, no checklist do deploy (item 1.1).

A documentação da AWS diz que os discos de bloco anexados do Lightsail e os snapshots deles são criptografados em repouso por padrão, com chaves que o Lightsail gerencia. Ela não confirma o mesmo para o disco do sistema da instância.

## Decisão

1. **Disco de bloco extra.** Os PDFs (`MEDIA_ROOT`) e os dados do PostgreSQL ficam num disco de bloco do Lightsail anexado à instância, e não no disco do sistema. Custo estimado: de US$ 1 a US$ 2 por mês.
2. **Backup cifrado com age.** O backup do banco e a cópia dos PDFs saem da instância já cifrados com age. A chave privada fica fora do servidor, no gerenciador de senhas do Edwu. O prazo de guarda é o de 30 dias (ADR 0037).
3. **Sem criptografia por arquivo na aplicação.** O Django continua com o `FileSystemStorage`. Não há storage próprio nem chave de aplicação para os PDFs.
4. **Conferência no deploy.** Ao criar o disco, conferir no console do Lightsail que a criptografia está ativa e anotar o resultado em `docs/deploy.md`.

## Consequências

**Positivas**
- Quase nenhum código novo: muda o volume do `MEDIA_ROOT` e do PostgreSQL no compose de produção.
- Sem chave de aplicação para guardar nem perder; a perda da chave do age afeta só os backups.
- O disco, os snapshots e os backups ficam protegidos em repouso.

**Negativas**
- A criptografia do disco é gerenciada pela AWS: protege contra acesso ao armazenamento físico e a snapshots, mas não contra quem entra no servidor em execução ou na conta AWS.
- A AWS não confirma a criptografia do disco do sistema. Por isso nenhum dado de alunos fica nele.
- O disco extra tem custo mensal e precisa de alerta de uso (checklist do deploy, item 9).

**Alternativas consideradas**
- **Criptografia na aplicação** (storage próprio que cifra cada PDF com chave no `.env`): protege também contra acesso ao disco já montado, mas exige código, gestão e backup da chave. Desproporcional para o projeto agora; pode ser revista num novo ADR.
- **Só o disco do sistema:** custo zero, mas sem confirmação da AWS de que está criptografado.
