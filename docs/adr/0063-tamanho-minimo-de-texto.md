# ADR 0063: Tamanho mínimo de texto de 14px

- **Status:** Aceita (o Edwu pediu o aumento em 23/12/2026)
- **Data:** 2026-12-23
- **Tipo:** Produto e acessibilidade
- **Decisões relacionadas:** ADR 0005, 0013, 0046

## Contexto

O design system dizia que nenhum texto teria menos de 14px, exceto o selo. Uma auditoria achou textos de 12px e 13px no nível das notas, nas etiquetas, no menu, nos rótulos da tabela no celular, na ficha compacta, no selo dos marcadores e nos emails.

## Decisão

Nenhum texto do site ou dos emails tem menos de 14px, **sem exceção para o selo**. `tests/test_tipografia.py` confere o CSS e os templates.

## Alternativas consideradas

- **Registrar 12px como exceção para selos, etiquetas e níveis:** manteria o visual, mas com texto difícil de ler.

## Consequências

- Etiquetas, selos, rótulos e o nível das notas ficam um pouco maiores e podem quebrar linha mais cedo em telas estreitas.
- O WCAG 2.1 AA não exige um tamanho mínimo; esta é uma regra do projeto.
