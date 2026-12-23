# ADR 0060: Limite de tamanho dos envios no navegador e na requisição

- **Status:** Aceita (o Edwu pediu o limite no frontend e no backend); o teto de 12 MB, escolhido na implementação, foi aprovado por ele em 23/12/2026
- **Data:** 2026-12-23
- **Tipo:** Segurança e interface
- **Decisões relacionadas:** ADR 0011, 0017, 0025, 0040

## Contexto

Há dois envios de arquivo: o PDF da redação (10 MB) e a imagem do texto motivador (5 MB). O servidor já recusava o que passasse do limite, mas só depois de receber o arquivo inteiro: a pessoa esperava o upload para ser recusada, e nada impedia uma requisição de centenas de MB de ser gravada em disco antes da recusa.

## Decisão

1. **No navegador:** ao escolher um arquivo acima do limite, a seleção é desfeita e o campo explica o tamanho e o limite. O valor do limite e o texto vêm do servidor, em `data-*` (ADR 0025). Sem JavaScript, vale a checagem do servidor.
2. **No servidor:** os limites por arquivo continuam nos serviços. Um middleware recusa com 413, antes de ler o corpo, a requisição com mais de 12 MB (`LIMITE_DA_REQUISICAO`): o maior arquivo aceito e folga para o formulário.
3. **Fora:** o número de páginas do PDF continua conferido só no servidor, para não abrir o arquivo no navegador.

## Consequências

- Um limite novo maior que 10 MB exige aumentar também o teto da requisição (há teste para isso).
- No deploy, o proxy (Caddy) deve ter o mesmo teto.
- Na Vercel, que é só ambiente de teste, a plataforma barra o corpo acima de 4,5 MB antes do Escriba; o teto lá é o dela.
