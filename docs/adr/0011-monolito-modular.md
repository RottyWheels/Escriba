# ADR 0011: Monólito modular como estilo arquitetural

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Estilo arquitetural
- **Características relacionadas:** ADR 0001 a ADR 0010

## Contexto

O RedaWrite tem três características motoras: segurança (ADR 0001), integridade de dados (ADR 0002) e testabilidade (ADR 0003). A viabilidade (ADR 0010) funciona como limite: o sistema é gratuito e é construído e mantido por uma pessoa, como projeto pessoal. A carga é de um campus, concentrada perto dos prazos das atividades.

Foram comparados três estilos do catálogo de Richards e Ford: monólito modular, arquitetura em camadas e arquitetura baseada em serviços. Microkernel, microsserviços, orientada a eventos, pipeline e baseada em espaço foram descartados. A comparação completa está no documento de estilos arquiteturais.

| Característica | Monólito modular | Camadas | Baseada em serviços |
| --- | --- | --- | --- |
| Segurança | Boa | Boa | Média |
| Integridade de dados | Boa | Boa | Média |
| Testabilidade | Boa | Média | Boa |
| Manutenibilidade | Boa | Média | Boa no código, média na operação |
| Usabilidade e acessibilidade | Neutra | Neutra | Neutra |
| Privacidade | Boa | Boa | Média |
| Auditabilidade | Boa | Boa | Média |
| Extensibilidade | Média | Média | Boa |
| Disponibilidade | Média | Média | Boa |
| Viabilidade | Boa | Boa | Fraca |

## Decisão

O RedaWrite será um monólito modular: uma única aplicação, implantada de uma vez, com um único banco de dados, dividida em módulos por domínio.

1. **Contas e turmas:** registro, login, aprovação de professor pelo administrador, turmas e vínculo aluno–turma.
2. **Atividades:** atividades, prazos e textos motivadores.
3. **Redações:** envio e edição da redação, validação de prazo.
4. **Correção:** marcadores, comentários, notas por competência e resultado.

Regras:

- Um módulo não acessa as tabelas de outro; usa a interface pública do outro módulo.
- A autorização é um componente transversal, chamado por todos os módulos no servidor, nunca nas telas.
- Dentro de cada módulo, as regras de negócio ficam separadas da interface e do acesso a dados, para serem testadas sem navegador.
- O tipo de marcador é dado, não código fixo (ADR 0008).

## Consequências

**Positivas**

- Um banco e transações ACID garantem as regras de nota, prazo e correção (ADR 0002).
- Uma única camada de autorização fecha as falhas do sistema antigo (ADR 0001).
- Cada módulo corresponde a um grupo de requisitos, então uma mudança fica em um lugar só (ADR 0004).
- Um único deploy e hospedagem barata (ADR 0010).
- Um módulo pode virar serviço no futuro sem reescrever os outros.

**Negativas**

- As fronteiras entre módulos dependem de disciplina e precisam de verificação automática.
- Uma falha derruba o sistema inteiro; o risco perto dos prazos é tratado com implantação estável e backup (ADR 0009).
- O sistema escala só como um todo, o que é suficiente para um campus.

## Como medir (fitness functions)

- Verificação automática de dependências: nenhum módulo importa a camada de dados de outro e não há ciclos entre módulos.
- Todas as rotas passam pelo componente de autorização (teste que lista as rotas e confere).
- As regras de negócio de cada módulo têm testes que rodam sem banco real e sem navegador.

## Referências

- RICHARDS, Mark; FORD, Neal. *Fundamentals of Software Architecture*. O'Reilly.
- Documento de estilos arquiteturais: https://claude.ai/artifact/TeSrhVrkwh1VaDFsaT1f9G

## Revisões

- 2026-12-12: o TCC já foi entregue e a reformulação é um projeto pessoal, sem prazo; a menção ao prazo do TCC foi retirada.
- 2026-12-13: uma tela que junta dados de dois módulos fica no módulo de cima. A lista de atividades do aluno, que mostra também o envio da redação, passou de `atividades` para `redacoes` (mesmo endereço `/minhas-atividades/`), e `atividades.servicos` passou a expor o escopo das atividades. Assim um módulo de baixo nunca depende de um de cima (decisão do Edwu, ADR 0023).
- 2026-12-13: os templates de redações têm links para as rotas de correção. É uma dependência para cima só em template, aceita porque o import-linter não a vê e nenhum código Python de baixo importa o de cima (decisão do Edwu, ADR 0024).
- 2026-12-13: novo módulo `denuncias`, na camada mais alta abaixo de `config`, com contrato próprio no import-linter (decisão do Edwu, ADR 0026).
