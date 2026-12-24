# ADR 0064: Vocabulário da interface

- **Status:** Aceita (o Edwu aprovou a revisão dos textos em 23/12/2026)
- **Data:** 2026-12-23
- **Tipo:** Produto
- **Decisões relacionadas:** ADR 0025, 0027

## Contexto

Uma revisão dos textos encontrou termos diferentes para a mesma coisa: "email" e "e-mail", "Criar conta" e "Cadastrar-se", "verificação em duas etapas", "autenticação de dois fatores" e "MFA", "Status" e "Situação". Boa parte vinha do catálogo pronto do django-allauth.

## Decisão

1. A interface usa **email**, **Criar conta**, **verificação em duas etapas** e **Situação**. "MFA" fica só no código, nos comandos do servidor e na documentação.
2. As frases do allauth que usam outros termos são traduzidas no catálogo do projeto, que vale sobre o dele. A lista fica em `contas/traducoes_allauth.py`.
3. Na lista de atividades, o botão que abre a tela de envio diz **Escrever**, como no painel. Na correção, o botão que guarda as notas diz **Salvar sem concluir**, para não se confundir com o rascunho do aluno.
4. Mensagem de erro e tela vazia dizem, quando há o que fazer, o próximo passo.

## Consequências

- Uma versão nova do allauth pode trazer frases com os termos antigos. Elas entram na mesma lista.
- Os rótulos de três eventos da auditoria mudam, com uma migração que não altera dados.
