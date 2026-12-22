# ADR 0053: Página própria para o erro 500, sem menu e sem detalhes do erro

- **Status:** Aceita (o Edwu delegou as decisões desta melhoria em 22/12/2026)
- **Data:** 2026-12-22
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0013, 0025, 0042

## Contexto

Os erros 403 e 404 já usam o visual do Escriba. Uma falha interna ainda mostrava a página crua do Django, em inglês ("Server Error (500)"). O Django renderiza o `500.html` sem request, usuário nem context processors, para que a própria página de erro dependa do mínimo possível.

## Decisão

1. **`500.html` estende o `base.html`**, com o mesmo visual das páginas 403 e 404, sem consultar o banco.
2. **Sem menu principal.** Sem o usuário no contexto, o menu ofereceria "Entrar" e "Criar conta" a quem já está conectado. O logo, o link "Voltar ao início" e o rodapé continuam.
3. **Sem detalhes do erro e sem promessa de aviso.** O texto não diz que a equipe foi avisada, porque o monitoramento (ADR 0042) ainda não está no ar.
4. **O texto pede para conferir antes de repetir** um envio, já que a falha pode ter ocorrido depois de ele ser gravado.

## Consequências

- Se o próprio template falhar, o Django ainda cai na página crua.
- Uma mudança no `base.html` que passe a exigir o usuário ou o request precisa considerar o 500; o teste em `tests/test_smoke.py` cobre a página.
