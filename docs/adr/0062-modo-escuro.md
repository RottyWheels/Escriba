# ADR 0062: Modo escuro

- **Status:** Aceita (o Edwu aprovou a proposta em 23/12/2026); as escolhas do item 5, feitas na implementação, foram aprovadas por ele em 23/12/2026
- **Data:** 2026-12-23
- **Tipo:** Produto e implementação
- **Decisões relacionadas:** ADR 0013, 0027, 0046, 0053

## Contexto

O Escriba só tinha tema claro. O Edwu recebeu uma proposta visual do modo escuro e aprovou as três recomendações. Também apontou que a página inicial, no escuro, usava a logo do tema claro.

## Decisão

1. **Como liga:** o site segue o aparelho. Em "Minha conta", a pessoa pode escolher Automático, Claro ou Escuro. A escolha fica em um cookie deste navegador (`tema`, um ano, `HttpOnly`, `SameSite=Lax`), sem nada no banco.
2. **Folha da redação:** escura, como o resto da tela.
3. **Contornos:** dourados (`--color-contorno`), com sombra mais escura (`--color-sombra`). No claro, os dois continuam na cor da tinta.
4. **Paleta:** o mesmo "papiro e tinta" à noite: fundo marrom quase preto, texto cor de papiro e os mesmos pigmentos, mais claros. Só os valores dos tokens mudam, então os componentes não ganham regra própria.
5. **Escolhas da implementação:**
   - O controle são três botões de envio dentro do menu, sem JavaScript. Trocar o tema recarrega a página.
   - Quem não entrou na conta não vê o controle. O cookie de uma escolha anterior continua valendo depois de sair.
   - A impressão sai sempre clara. Emails, páginas de PDF e imagens enviadas não são escurecidos.
   - O QR code da verificação em duas etapas ganha fundo branco, para a câmera ler.
   - As logos usam as versões escuras que já estavam no repositório. O ícone da aba segue só o aparelho, não a escolha feita no site.
   - A página de privacidade passa a citar o cookie do tema.
   - As páginas de erro 500 e 413 são montadas sem a requisição e seguem só o aparelho.

## Alternativas consideradas

- **Só seguir o aparelho:** menos código, mas sem escolha para quem quer o contrário do aparelho.
- **Guardar a escolha no perfil:** valeria em todos os aparelhos, mas pede migração e mais um dado pessoal.
- **`light-dark()` do CSS:** um valor por linha, mas navegadores anteriores a 2024 ficariam sem cor nenhuma. Por isso os valores escuros são repetidos em dois blocos, e um teste confere que são iguais.

## Consequências

- Cor nova em `static_src/css/app.css` precisa do valor escuro nos dois blocos; `tests/test_tema.py` falha se faltar.
- Os testes ponta a ponta passam o axe-core no escuro em telas principais (`e2e/test_tema.py`). Na implementação, a suíte inteira também passou uma vez com o aparelho no escuro.
