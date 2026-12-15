# ADR 0031: Decisões do atendimento a pedidos de dados, do cadastro por perfil, do email ao professor e da CSP

- **Status:** Aceita
- **Data:** 2026-12-15
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0017, 0020, 0025, 0026, 0027, 0030

## Contexto

Sete itens que faltavam foram implementados em 2026-12-15, em branches empilhadas. Escolhas feitas no código sem estarem em ADR foram apresentadas ao Edwu, que as aprovou na conversa do projeto. O ADR 0030 trata dos três riscos aceitos e da correção de dados; este registra o resto.

## Decisão

**Frases do allauth em inglês.** A frase "Already have an account?" do cadastro vem traduzida pelo catálogo do projeto, com um módulo de `gettext_noop` (`contas/traducoes_allauth.py`). O compose e o job E2E do CI compilam o catálogo (`compilemessages`) ao subir.

**Cadastro por perfil (RF01, RF02).** O perfil é escolhido antes do formulário (`?perfil=aluno` ou `professor`). A matrícula vira "Matrícula" ou "SIAPE" conforme o perfil, e a declaração de 12 anos vale só para o aluno. O aluno pede a turma pelo código depois de entrar.

**Destino do login (RF04).** Professor aprovado vai às atividades; aluno com turma aprovada, às atividades dele; os demais (administrador, professor pendente, aluno sem turma aprovada) vão ao painel.

**Email ao professor.** Ao aprovar ou recusar o cadastro, o professor recebe um email (RF35). O texto não tem link para o site. O envio sai depois do commit; se falhar, a decisão vale e o erro vai ao log só com o id.

**Atendimento a pedidos de dados (RF36, LGPD).**
- Só o administrador, depois de reautenticar. A conta é achada pelo email ou pela matrícula exatos, por POST, para o dado não ficar no endereço.
- A exportação é um ZIP com `dados.json`, os PDFs e as imagens. Das correções entram só as concluídas, e a trilha de auditoria não traz ids de outras pessoas. Cada exportação gera o evento `dados_exportados`.
- A exclusão exige digitar o email da conta e marcar a confirmação. Aluno é apagado; professor é anonimizado e as turmas são arquivadas. Antes, o nome e o email são copiados para as denúncias ainda sem resposta, para a resposta chegar.
- A confirmação de identidade de quem pede é feita fora do sistema; o procedimento escrito continua pendente.

**CSP em bloqueio.** A política do ADR 0017 deixa de só relatar (`SECURE_CSP`). Não há endpoint de relatórios: os testes E2E vigiam as violações e falham se uma tela violar a política. A diretiva `form-action 'self'` não foi adicionada; fica como melhoria a decidir.

**Textos legais.** Termos, privacidade e riscos continuam rascunhos, à espera de revisão jurídica. Os pontos a revisar são as bases legais, os direitos da LGPD, o registro de IP nos logs do servidor (prazo ainda indefinido), a frase sobre o Marco Civil e a confirmação de identidade.

**Demais riscos aceitos.** Seguem as recomendações de `docs/revisao-dos-riscos-aceitos.md`: encerrados a CSP sem relatórios, o PDF só como download e a correção antes do prazo; o isolamento de rede do sanitizador fica para o deploy; os outros ficam como estão.

## Consequências

**Positivas**
- O pedido de acesso e de exclusão do RF36 passa a ter atendimento no sistema, com auditoria.
- Uma violação da CSP em qualquer tela do E2E reprova o CI.

**Negativas**
- Violação da CSP em produção só aparece no navegador de quem a sofre.
- Quem atende precisa de um procedimento de identidade que ainda não existe.

## Como medir (fitness functions)

- `tests/test_atendimento.py`, `tests/test_servicos_contas.py`, `tests/test_autenticacao.py`, `tests/test_smoke.py::test_csp_bloqueia` e `e2e/test_csp.py`.

## Referências

- Lista de escolhas apresentada ao Edwu e aprovada em 2026-12-15 (conversa do projeto).
