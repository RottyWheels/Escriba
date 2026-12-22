# ADR 0012: Django como framework do backend

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Tecnologia
- **Decisões relacionadas:** ADR 0001 a ADR 0011

## Contexto

O ADR 0011 definiu o RedaWrite como um monólito modular com quatro módulos: contas e turmas, atividades, redações e correção. As características motoras são segurança (ADR 0001), integridade de dados (ADR 0002) e testabilidade (ADR 0003), com a viabilidade (ADR 0010) como limite. O RNF11 exige tecnologia com suporte ativo de segurança. O TCC original já foi entregue; a reformulação é um projeto pessoal, sem data de entrega, então o que importa é um suporte longo.

Foram comparadas cinco opções, com versões e datas de suporte conferidas em 12/12/2026:

| Opção | Versão | Suporte de segurança até | Fronteiras de módulo |
| --- | --- | --- | --- |
| Django (Python) | 6.1.4; 5.2 LTS; 6.2 LTS prevista para abr/2027 | 6.1: 31/12/2027; 5.2: 30/04/2028; 6.2: abr/2030 | import-linter |
| Spring Boot 4 + Spring Modulith (Java) | Boot 4.1; Modulith 2.0 | Boot 4.1: 31/07/2027 (gratuito) | Nativa |
| ASP.NET Core (C#) | .NET 10 LTS | 14/11/2028 | Bibliotecas de teste de arquitetura |
| Laravel (PHP) | 13 | 17/03/2028 | Ferramentas de análise de dependências |
| NestJS (TypeScript) | 12 | Sem política formal | Módulos nativos, sem isolar dados |

Ruby on Rails 8.1 também foi considerado. É viável para um monólito, mas exigiria aprender Ruby, tem mercado menor no Brasil e a versão 8.1 tem segurança só até 10/10/2027.

Além dos requisitos, há a intenção de permitir marcadores sobre redações em PDF: o PDF é exibido no navegador com PDF.js e o backend guarda as coordenadas de cada marcador. Para processar PDFs no servidor, Python tem bibliotecas maduras como o PyMuPDF.

## Decisão

O backend do RedaWrite será feito em Django.

- Cada módulo do ADR 0011 é uma app Django, com um arquivo de serviços como interface pública.
- Contratos do import-linter impedem que uma app importe os modelos de outra, e rodam junto com os testes.
- A autorização centralizada (ADR 0001) fica num pacote comum chamado por todas as views; não depende só dos decoradores de login do Django.
- O painel de administração do Django atende a aprovação de contas de professor (RF30).

**Versão:** começar na Django 6.1 (segurança até 31/12/2027) e atualizar para a 6.2 LTS quando ela sair, em abril de 2027, com segurança até abril de 2030. Depois disso, seguir o novo ciclo anual do Django, com versões de três anos de suporte a partir de 2028.

## Consequências

**Positivas**

- Proteção contra CSRF, escape automático de HTML e consultas parametrizadas vêm ligados por padrão (ADR 0001).
- O ORM oferece transações e restrições de unicidade e de valores (ADR 0002).
- Ferramenta de testes integrada (ADR 0003).
- O autor já conhece o framework do sistema antigo, o que reduz o tempo de aprendizado (ADR 0010).
- Hospedagem barata e bibliotecas Python para PDF.

**Negativas**

- Django não impõe fronteiras entre apps; elas dependem do import-linter e de disciplina (ADR 0011).
- O framework não impede o erro que o sistema antigo cometeu, de esquecer a checagem de dono; a camada de autorização precisa ser construída e testada.
- A tela de correção, com marcadores sobre texto e PDF, exige JavaScript além dos templates do Django.
- Uma atualização de versão (6.1 para 6.2 LTS) está prevista para 2027.
- O PyMuPDF é distribuído sob licença AGPL ou comercial; se for usado, a licença precisa ser compatível com a do projeto.

## Como medir (fitness functions)

- Os contratos do import-linter passam a cada mudança.
- A versão do Django em uso tem suporte de segurança ativo (verificação periódica das dependências).
- Testes de autorização cobrem todas as views (ADR 0001).

## Referências

- Documento de tecnologias para o backend: https://claude.ai/artifact/K2z9qwaztKUvtuMFGXEtv7
- endoflife.date, Django: https://endoflife.date/django
- Django is moving to an annual release cycle: https://djangoproject.com/weblog/2026/aug/10/annual-release-cycle
- import-linter: https://import-linter.readthedocs.io/

## Revisões

- 2026-12-12: a estratégia de versão deixou de ser provisória. O TCC já foi entregue e o projeto não tem prazo, então a meta é a 6.2 LTS, começando na 6.1.
- 2026-12-13: a aprovação de professores e a administração de alunos (busca e troca de turma) usam telas próprias em `/administracao/`, que gravam a auditoria, em vez do `/admin/` do Django. O `/admin/` fica só para consulta de usuários e turmas e para o cadastro de campus (decisão do Edwu, ADR 0022).
- 2026-12-22: o painel do Django deixa de existir no fim do plano do ADR 0048: campus, auditoria, consulta de usuários e turmas e redefinição de MFA ganham telas próprias e o `/admin/` é desligado.
