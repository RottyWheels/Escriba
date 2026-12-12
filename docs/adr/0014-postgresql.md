# ADR 0014: PostgreSQL como banco de dados

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Tecnologia
- **Decisões relacionadas:** ADR 0002, 0004, 0006, 0009, 0011, 0012

## Contexto

O RedaWrite é um monólito modular em Django (ADR 0011 e 0012) com um único banco de dados. A integridade de dados é uma característica motora (ADR 0002): uma redação por aluno por atividade (RN06), notas só nos seis valores do ENEM (RN08), uma correção por redação (RN11) e prazo validado no servidor (RS01). Essas regras devem ser garantidas também no banco, com transações e restrições.

O sistema antigo usava SQLite, com o arquivo do banco versionado no repositório (RS07). O RNF06 pedia "começar simples e migrar para um banco robusto"; como o sistema novo começa vazio (RN16), não há dado a migrar e não há motivo para começar num banco e trocar depois.

Versões do PostgreSQL com suporte em 12/12/2026:

| Versão | Versão menor atual | Lançamento | Fim do suporte |
| --- | --- | --- | --- |
| 19 | 19.0 | 19/11/2026 | 19/11/2031 |
| 18 | 18.7 | 25/09/2025 | 14/11/2030 |
| 17 | 17.12 | 26/09/2024 | 08/11/2029 |

O Django 6.1 aceita PostgreSQL 15 ou mais novo, com o driver psycopg 3.1.12 ou mais novo.

## Decisão

O banco de dados do RedaWrite é o PostgreSQL, em todos os ambientes: desenvolvimento, testes e produção.

- **Versão:** PostgreSQL 18 (suporte até 14/11/2030). A 19 saiu há menos de um mês e ainda está na primeira versão menor; a migração para ela fica para quando tiver algumas correções e estiver disponível nos serviços de hospedagem.
- **Driver:** psycopg 3, recomendado pelo Django (o psycopg2 deve ser descontinuado).
- **Regras no banco:** as regras de RN06, RN08 e RN11 viram restrições declaradas nos modelos do Django (unicidade e verificação de valores), e as operações que mexem em mais de uma tabela rodam em transação.
- **Paridade:** o mesmo PostgreSQL roda localmente, para que testes e produção se comportem igual.
- **SQLite descartado:** não é usado nem no desenvolvimento.

## Consequências

**Positivas**

- Restrições e transações garantem as regras mesmo contra requisições diretas (ADR 0002).
- Desenvolvimento, testes e produção usam o mesmo banco, sem diferenças de comportamento escondidas.
- Bom suporte do Django: tipos JSON, restrições de verificação e índices parciais.
- Suporte longo: a versão 18 tem correções até novembro de 2030.
- Banco e arquivos enviados ficam fora do repositório (RS07), ao contrário do sistema antigo.

**Negativas**

- O desenvolvimento local precisa de um servidor PostgreSQL (instalado ou em contêiner), mais trabalho que o arquivo único do SQLite.
- A hospedagem precisa oferecer PostgreSQL, o que pode ter custo (ADR 0010).
- Backups e restauração precisam ser configurados e testados (ADR 0009).
- Uma migração para a versão 19 está prevista nos próximos anos.

## Como medir (fitness functions)

- A suíte de testes roda contra PostgreSQL, nunca contra SQLite.
- Testes que tentam violar RN06, RN08 e RN11 recebem erro do banco, além da validação da aplicação.
- Backup diário com restauração testada (ADR 0009).
- A versão do PostgreSQL em uso está dentro do período de suporte.

## Referências

- PostgreSQL Versioning Policy: https://www.postgresql.org/support/versioning/
- Django 6.1, notas sobre bancos de dados: https://docs.djangoproject.com/en/6.1/ref/databases/
