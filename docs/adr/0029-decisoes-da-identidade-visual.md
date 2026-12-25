# ADR 0029: Decisões de implementação da identidade visual

- **Status:** Aceita
- **Data:** 2026-12-13
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0013, 0016, 0018, 0022, 0025, 0027

## Contexto

O design system "papiro e tinta" (ADR 0022) tinha tokens, fontes e seis componentes, mas as telas ainda usavam HTML semântico com Tailwind mínimo. Ao aplicá-lo em todas as telas, 13 escolhas foram feitas no código sem estarem escritas em nenhum ADR. Elas foram listadas para revisão, e o Edwu aprovou todas como estão implementadas em 2026-12-13.

## Decisão

As decisões abaixo valem como estão no código (decisão do Edwu, 2026-12-13).

**Moldura das telas** (`templates/base.html`)

1. **Cabeçalho:** a assinatura do Escriba (`escriba-assinatura.svg`) substitui o símbolo com o texto.
2. **Friso:** uma faixa decorativa de 6px no topo, com rubrica, ocre, azul-egípcio e malaquita, escondida do leitor de tela.
3. **Página atual:** a navegação marca a página atual com `aria-current="page"` e um sublinhado grosso na rubrica, sem depender só da cor.
4. **Mensagens:** as mensagens do Django usam o visual de aviso, com cor e ícone pelo nível (`componentes/_mensagem.html`), dentro da região `role="status"` que já existia.
5. **Links:** todo link fica sublinhado, na cor rubrica-forte. Os botões ficam de fora.

**Padrões de tela** (`static_src/css/app.css` e catálogo `/design/`)

6. **Classes novas:** topo de página com a ação principal (`pagina-topo`), introdução, ficha (`dl`), tabela, lista de itens com ações, lista de links, grade de cartões, filtros, paginação, texto corrido e abertura.
7. **Ações como botões:** criar turma, criar atividade, novo texto motivador e fazer denúncia viram o botão principal no topo da página. Editar e arquivar são botões secundários; excluir, recusar e remover são botões de perigo.
8. **Painel:** as seções viram uma grade de cartões, e o aviso de professor pendente usa o componente de aviso.
9. **Página inicial:** um bloco de abertura com o símbolo e os botões Entrar e Criar conta, ou Painel para quem já entrou.
10. **Allauth:** as telas do django-allauth ganham o visual dos campos pela classe `.allauth`, e `allauth/elements/button.html` escolhe a variante do botão pelas tags do allauth (danger, secondary, link).
11. **Redação em texto:** na página da redação, o texto aparece na folha pautada (`.folha`), como na correção.
12. **Rádios e caixas de seleção:** na cor da marca (`accent-color`), com área de toque de 44px.
13. **Situação da turma:** Ativa ou Arquivada aparece como etiqueta na lista de turmas.

Os marcadores de correção continuam pelos tipos de erro (ADR 0018 e 0024), não pelas competências do ENEM, e nenhum texto para o usuário mudou (ADR 0025).

## Consequências

**Positivas**

- Todas as telas seguem o design system, inclusive as do allauth.
- O axe-core não achou violações de WCAG 2.1 A e AA em 27 telas, também na largura de celular, e os testes E2E do ADR 0027 continuam passando.

**Riscos e limitações aceitos**

- As tabelas não rolam na horizontal: em telas estreitas, o texto das células quebra.
- `allauth/elements/button.html` é uma cópia adaptada do template do allauth e precisa ser conferida quando o allauth for atualizado.
- A verificação manual com o NVDA continua pendente (ADR 0016).

## Referências

- Lista de decisões da identidade visual, aprovada pelo Edwu em 2026-12-13 (conversa do projeto).

## Revisões

- 2026-12-25: o ADR 0073 refaz a página inicial (item 9).
