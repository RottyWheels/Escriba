# ADR 0066: Limites contra a derrubada do site

- **Status:** Proposta (o Edwu aprovou as correções em 25/12/2026; os valores abaixo aguardam revisão)
- **Data:** 2026-12-25
- **Tipo:** Segurança e disponibilidade
- **Decisões relacionadas:** ADR 0017, 0020, 0030, 0051, 0058, 0060

## Contexto

Uma revisão de segurança mostrou que um único usuário conseguia ocupar os dois workers, gastar memória ou disco sem limite, gravar datas que o sistema não lê de volta ou impedir a exclusão de uma conta. Faltavam tetos.

## Decisão

| Onde | Limite |
|---|---|
| PDF depois de sanitizado | até 20 MB; a lista de anotações é filtrada no lugar, sem cópias |
| Processos de PDF | um por vez em todo o sistema (trava do PostgreSQL); quem chega espera até 3 s e é convidado a tentar de novo |
| Envio de PDF | 20 por hora por usuário |
| Download do PDF marcado | 60 por hora por usuário; sem área marcada, sai o PDF guardado, sem processo |
| Comparação de versões | sem destaque acima de 4.000 palavras ou de 200.000 pares de palavras iguais |
| Marcadores | 500 por correção, contando cada ocorrência de uma repetição |
| Imagem de texto motivador | 40 milhões de pixels |
| Cópia da correção na denúncia | 20.000 caracteres |
| Datas | prazo até 2 anos à frente; início até 1 ano atrás; o banco recusa datas fora de 2000 a 2099 |
| Proxy | o allauth confia em um proxy (`ALLAUTH_TRUSTED_PROXY_COUNT = 1`) |
| Contas excluídas | o domínio `anonimo.invalid` é recusado no cadastro e o endereço ganha um trecho aleatório |

## Alternativas consideradas

- **Guardar o PDF marcado pronto:** evitaria o processo a cada download, mas pede armazenamento e invalidação. O limite por usuário e a fila de um bastam por ora.
- **Fila fora da requisição (Celery e afins):** mais peças para operar num servidor pequeno.

## Consequências

- Perto do prazo, um envio de PDF pode pedir nova tentativa se outro estiver em processamento.
- Várias contas em conjunto ainda conseguem ocupar a vez do PDF; o resto do site segue no ar.
- No deploy, o gunicorn só pode ser alcançado pelo proxy, que precisa sobrescrever `X-Forwarded-For`.
- As migrações falham se já houver no banco uma data fora do intervalo ou uma cópia maior que o teto.
