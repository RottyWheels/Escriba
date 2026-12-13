# ADR 0027: Decisões de implementação dos testes ponta a ponta

- **Status:** Aceita
- **Data:** 2026-12-13
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0013, 0016, 0017, 0019

## Contexto

O ADR 0016 pede cinco testes E2E com pytest-playwright e axe-core, incluindo navegação só por teclado e a verificação do RNF12, rodando num job próprio do CI. Na implementação, 14 escolhas foram feitas no código sem estarem escritas em nenhum ADR. Elas foram listadas para revisão, e o Edwu aprovou todas como estão implementadas em 2026-12-13.

## Decisão

As decisões abaixo valem como estão no código (decisão do Edwu, 2026-12-13).

**Onde ficam e como rodam**

1. **Pasta:** os testes ficam em `e2e/`, na raiz, fora do `testpaths`. A suíte comum e a cobertura não mudam, e o job `check` não precisa de navegador.
2. **Dependências:** grupo de dependências `e2e` no `pyproject.toml`, com `playwright==1.66.0` e `pytest-playwright>=0.10.0`, separado do grupo `dev`.
3. **axe-core:** a versão 4.14.1 vem pelo `scripts/axe.py`, do registro do npm, conferida pelo SHA-512, como o PDF.js. O `axe-playwright-python` não é usado.
4. **Imagem:** o alvo `e2e` do `Dockerfile` parte do `dev`. Ele instala a `libatomic1`, de que o Node.js embutido no Playwright precisa, e só o Chromium headless (`--only-shell`), em `/opt/ms-playwright`. A imagem oficial do Playwright não é usada, porque traz outra versão do Python.
5. **Compose:** serviço `e2e` no perfil `e2e`, com `shm_size` de 1 GB, que gera o CSS antes de rodar.
6. **Servidor e banco:** o servidor é o `live_server` do pytest-django, com o banco de teste. Cada teste usa `transaction=True` e `serialized_rollback=True`, para os tipos de marcador semeados pelas migrações voltarem.

**O que os testes fazem**

7. **Dados de partida pelas fábricas:** o administrador, o professor aprovado com TOTP nos testes 2 a 5, a segunda atividade e as redações do teste 3 são criados direto no banco. O fim do prazo também é feito no banco (`encerrar_prazo`), porque a tela não aceita prazo no passado.
8. **TOTP real:** o código é calculado no teste (RFC 6238). Se o código do período já foi usado, o teste espera o próximo, porque o allauth recusa o mesmo código duas vezes.
9. **Escopo do axe:** só as tags `wcag2a`, `wcag2aa`, `wcag21a` e `wcag21aa`, sem as best-practices. Ele roda nas telas principais, não em todas, e nenhuma regra é desativada.
10. **Teclado:** a navegação só por teclado é testada no marcador do texto e no formulário de denúncia. A ordem de foco do site inteiro não é testada.

**CI**

11. **Job `e2e`:** é separado, com o PostgreSQL de serviço e as actions fixadas pelos mesmos SHAs. Roda nos gatilhos atuais do CI (pull requests e push na `main`), com `--tracing retain-on-failure` e `--screenshot only-on-failure`. A pasta `test-results/` só é enviada como artefato quando o job falha.
12. **Aviso do pytest-base-url:** o `e2e/conftest.py` ignora só o aviso de depreciação do pytest-base-url, que vem com o pytest-playwright.

**Correções achadas pelo E2E**

13. **Página 404:** `templates/404.html` usa o layout do Escriba, com o título "Página não encontrada" e um link para o início. Ela não diz se o objeto existe.
14. **Ids das notas:** o formulário das notas usa ids com o prefixo `notas_` (`auto_id`), para o rótulo "Comentário geral" apontar para o campo certo. Os nomes dos campos no POST não mudaram.

## Consequências

**Positivas**

- O ADR 0016 está cumprido: cinco testes E2E com axe-core, teclado e RNF12, num job próprio do CI.
- O E2E já achou dois problemas que os testes de unidade e o axe não pegavam.

**Riscos e limitações aceitos**

- Os dados de partida pelas fábricas não exercitam as telas que os criariam.
- O axe não cobre todas as telas nem as best-practices.
- O TOTP pode fazer um teste esperar até 30 segundos.
- O job `e2e` ainda não está na regra de proteção da `main`; incluí-lo é uma configuração no GitHub.

**Fica para depois**

- A verificação manual com o NVDA continua antes de deploys que mudem as telas de marcação (ADR 0016).
- As frases do allauth que aparecem em inglês, como "sign in" na tela de cadastro.

## Referências

- Lista de decisões dos testes E2E, aprovada pelo Edwu em 2026-12-13 (conversa do projeto).
