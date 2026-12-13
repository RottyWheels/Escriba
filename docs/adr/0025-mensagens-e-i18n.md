# ADR 0025: Mensagens geradas no backend com o i18n do Django e códigos estáveis de erro

- **Status:** Aceita
- **Data:** 2026-12-13
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0003, 0004, 0005, 0012, 0013, 0016

## Contexto

Até o módulo de correção, as mensagens para o usuário eram escritas em português direto no código:

- 64 `ErroDeRegra` nos serviços;
- 7 `ValidationError` nos formulários;
- 33 chamadas de `messages`;
- 1 `PermissionDenied` com texto;
- rótulos, dicas e nomes dos modelos e formulários;
- o texto fixo dos templates;
- 2 frases montadas no JavaScript: o aviso de falha do PDF e o anúncio "aparece N vezes".

O `USE_I18N` já estava ligado, mas nada passava pelo gettext. Não havia catálogo de mensagens nem código de erro: os testes reconheciam um erro de regra pelo texto, e uma mudança de redação quebrava o teste.

O Edwu perguntou se as mensagens de erro saíam do backend e eram só mostradas pelo frontend. Diante do levantamento, escolheu o i18n completo do Django em 2026-12-13.

## Decisão

O texto para o usuário nasce no backend e passa pelo i18n do Django (decisão do Edwu, 2026-12-13).

- **Backend:** mensagens dos serviços, das views, dos formulários e dos modelos passam por `gettext`, `gettext_lazy` ou `ngettext`.
- **Templates:** só mostram. O texto fixo fica em `{% translate %}` ou `{% blocktranslate %}`, com `count` para o plural.
- **Catálogo:** as mensagens ficam num arquivo `.po` do português do Brasil, que continua sendo o idioma do texto-fonte.
- **JavaScript:** não escreve frases. Recebe do servidor o texto já traduzido.
- **Erros de regra:** cada `ErroDeRegra` tem um código estável, como `prazo_encerrado`, e cada `ValidationError` tem um `code`. O código não muda com o idioma nem com o texto, e é o que os testes e os logs usam.

## Consequências

**Positivas**

- Mudar a redação de uma mensagem não quebra os testes nem os logs, que olham o código.
- Traduzir o sistema passa a ser criar outro `.po`, sem mexer no código nem nos templates.
- Todo texto para o usuário fica num só catálogo, fácil de revisar.

**Negativas**

- O `.po` precisa ser regenerado quando um texto muda. Um texto novo sem gettext escapa do catálogo, se não houver verificação.
- Os templates ficam mais longos com as tags de tradução.
- O build ganha uma etapa, a compilação do catálogo, que exige o gettext.

## Revisões

- 2026-12-13: detalhes de implementação aprovados pelo Edwu como estão no código:
  - **Catálogo:** o `.po` pt_BR tem o `msgstr` vazio, e o Django mostra o original. É gerado por `scripts/mensagens.sh` sem número de linha, sem quebra e sem textos obsoletos, para só mudar quando um texto muda.
  - **Compilação:** o `.mo` fica fora do Git e é compilado no estágio `assets` do Dockerfile e no CI. O gettext só existe nas imagens `dev` e `assets`; a de produção recebe o `.mo` pronto.
  - **CI:** roda o `makemessages` e falha se o `.po` do commit estiver desatualizado, ignorando o `POT-Creation-Date`.
  - **JavaScript:** recebe as frases em atributos `data-*`, sem `JavaScriptCatalog`. Os valores `{trecho}` e `{n}` são preenchidos por `preencher()` (`static/js/correcao/posicoes.js`). O anúncio das ocorrências só leva o plural, porque aparece com 2 ou mais.
  - **Códigos:** `snake_case` em português, descrevendo a regra; a mesma regra usa o mesmo código em vários lugares (ex.: `sem_permissao`). `ErroDeRegra(mensagem, *, codigo)` tem `.mensagem` e `.codigo`. No formulário, o erro de regra vira `ValidationError(mensagem, code=codigo)`. O código de saída do sanitizador de PDF vira `pdf_invalido`, `pdf_com_paginas_demais`, `pdf_com_senha` ou `pdf_ilegivel`.
  - **Sem tradução, por ser interno:** `politica_autorizacao`, o `__str__` dos modelos, os logs, o comando `criar_administrador`, os erros das settings e o catálogo `/design/`, que só existe com `DEBUG`.
  - **Testes:** os testes de serviço conferem o código com `erro_de_regra()` (`tests/regras.py`) e mantêm o texto onde ele importa.
  - **Varreduras** (`tests/test_i18n.py` e `tests/varredura_templates.py`) falham com:
    - erro sem código;
    - texto para o usuário sem gettext, nos pontos conhecidos do Django;
    - texto fixo nos templates fora do `{% translate %}`;
    - string de 3 ou mais palavras no JavaScript.
  - **Templates:** frase com link vira um único `blocktranslate` com o HTML dentro; textos que dependiam de uma palavra interna (como a ação "arquivar") viram textos fixos por caso; `lang="pt-BR"` continua fixo.
