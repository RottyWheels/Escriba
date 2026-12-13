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
