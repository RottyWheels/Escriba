# ADR 0013: Frontend com templates Django, HTMX, Alpine.js, PDF.js e Tailwind CSS 4

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Tecnologia
- **Decisões relacionadas:** ADR 0001, 0003, 0005, 0010, 0011, 0012

## Contexto

O backend é Django (ADR 0012), organizado como monólito modular (ADR 0011). O sistema tem uma única tela muito interativa, a de correção, em que o professor marca trechos de texto e trechos ou áreas de redações em PDF (RF21–RF23, RF32, RF33). Cada marcador é um registro com posição no texto ou página e retângulo no PDF (RS06). PDFs vão até 10 MB e escaneados são aceitos, com marcação só por área (RNF14).

A interface precisa funcionar no celular (RNF02) e seguir a WCAG 2.1 nível AA, sem marcadores identificados só pela cor (RNF12). A segurança (ADR 0001) e a testabilidade (ADR 0003) favorecem manter lógica e permissões no servidor. A viabilidade (ADR 0010) pede uma linguagem principal e poucas ferramentas de build.

Alternativas consideradas, com versões de 12/12/2026:

| Tema | Escolhido | Descartados |
| --- | --- | --- |
| Abordagem | Templates Django + HTMX 2 + Alpine.js 3 | SPA com React 19.3, Vue 3.5 ou Svelte 5.60 e API separada |
| PDF | PDF.js 6.5 (Apache 2.0) | — |
| Marcação | Camada própria em JavaScript sem framework | recogito-react-pdf e react-pdf-highlighter (exigem React); SDKs pagos (Nutrient/PSPDFKit, Syncfusion) |
| CSS | Tailwind CSS 4.3.4 via CLI standalone | Bootstrap 5.3.9 (visual muito reconhecível), Tailwind com daisyUI (visual próprio), Pico CSS (pouco controle), Open Props (só variáveis) |

## Decisão

1. **Telas:** templates do Django, com HTMX 2 para atualizações parciais e Alpine.js para interações pequenas. Cada app do monólito modular traz seus próprios templates. O HTMX 4.0 (ago/2026) fica para quando virar a versão padrão no npm; a 2.x tem suporte por tempo indeterminado.
2. **Tela de correção:** um módulo JavaScript isolado. O PDF.js desenha os PDFs; uma camada própria converte a seleção do professor em posição (início e fim no texto, ou página e retângulo no PDF) e grava cada marcador no servidor, onde passa pela autorização (ADR 0001). Comentários são exibidos sempre como texto (RS05).
3. **CSS:** Tailwind CSS 4 puro, gerado pelo CLI standalone, sem Node.js no projeto. O motivo é liberdade estética: o RedaWrite terá identidade visual própria.
4. **Componentes:** menus, modais, abas, mensagens e o editor de marcadores são feitos pelo projeto, como *partials* de template reaproveitáveis.

## Consequências

**Positivas**

- Permissões e regras ficam no servidor, com escape automático e CSRF do Django (ADR 0001).
- As telas são cobertas pelos testes do Django; só a tela de correção precisa de testes de JavaScript (ADR 0003).
- Uma linguagem principal, sem Node.js e quase sem build (ADR 0010).
- O modelo de marcador é o mesmo para texto e PDF (RS06).
- Visual próprio, sem a aparência padrão de um framework de componentes.

**Negativas**

- A acessibilidade dos componentes fica por conta do projeto: foco visível, contraste de cada cor da paleta e dos marcadores, ARIA e teclado em modais e menus (RNF12).
- A camada de marcação é código próprio a construir e testar; é a parte de maior risco técnico e deve ser prototipada primeiro.
- O marcador de repetições (RF23) não funciona em PDFs escaneados, que não têm texto.
- PDFs escaneados não são lidos por leitor de tela; a lista de marcadores com comentários é o caminho acessível.
- Uma migração para HTMX 4 deve acontecer durante a vida do projeto.

## Como medir (fitness functions)

- Verificação automática com axe-core nas telas de envio, correção e resultado, sem violações WCAG 2.1 AA.
- Cada tipo de marcador é distinguível sem cor (estilo de sublinhado, ícone e rótulo).
- Telas principais funcionando numa largura de 360 px.
- Nenhum comentário ou marcação é inserido como HTML no navegador (teste com conteúdo malicioso).

## Referências

- Documento de tecnologias para o frontend: https://claude.ai/artifact/6XJ8gUEREsqLMjyiwTKVqm
- htmx 4.0.0 is released: https://four.htmx.org/announcements/2026-08-28-htmx-4.0.0-is-released
- PDF.js: https://github.com/mozilla/pdf.js/releases
- Tailwind CSS: https://github.com/tailwindlabs/tailwindcss/releases

## Revisões

- 2026-12-12: a CSP estrita do ADR 0017 (`script-src 'self'`, sem `unsafe-eval`) muda o uso das bibliotecas:
  - Alpine.js no build `@alpinejs/csp` (3.17.6). A lógica dos componentes fica em `Alpine.data()`; os atributos não usam expressões com atribuição, arrow functions nem template literals.
  - HTMX com `htmx.config.allowEval = false` e `includeIndicatorStyles = false`, sem `hx-on` e sem `js:` em `hx-vals`.
  - PDF.js com `isEvalSupported: false`, e a CSP libera `worker-src 'self' blob:`.
- 2026-12-13: o design system Escriba fica como está (decisão do Edwu, ADR 0022): direção visual "papiro e tinta", com tokens de cor e contrastes WCAG em `static_src/css/app.css`; fontes Literata e Atkinson Hyperlegible Next servidas pelo próprio servidor (SIL OFL 1.1); componentes de template em `templates/componentes/` (aviso, botão, campo, etiqueta, ícone e cartão de redação); logo, favicon e catálogo `/design/` só com `DEBUG`. O Tailwind 4.3.5 é baixado e conferido por SHA-256.
- 2026-12-13: no módulo de correção, HTMX e Alpine ficam para depois: as ações usam formulários com redirecionamento (PRG) e módulos JavaScript simples em `static/js/correcao/`. O PDF.js 6.5.438 é baixado do registro do npm e conferido pelo SHA-512 (`scripts/pdfjs.py`), só com biblioteca, worker, fontes padrão e wasm. O destaque das ocorrências usa a CSS Custom Highlight API (decisão do Edwu, ADR 0024).
- 2026-12-13: os templates só mostram texto: o texto fixo fica em `{% translate %}`, e o JavaScript não escreve frases, recebe do servidor o texto já traduzido (decisão do Edwu, ADR 0025).
- 2026-12-13: o design system vale em todas as telas, com cabeçalho e friso, padrões de tela no `app.css` e as telas do allauth com os campos e botões do Escriba (decisão do Edwu, ADR 0029).
