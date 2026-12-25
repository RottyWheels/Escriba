# ADR 0073: Ajustes dos painéis e página inicial com uma redação corrigida

- **Status:** Aceita (o Edwu aprovou em 25/12/2026)
- **Data:** 2026-12-25
- **Tipo:** Interface
- **Decisões relacionadas:** ADR 0018, 0029, 0046, 0059, 0072

## Contexto

Uma auditoria visual de quatro telas (início, painel do professor, painel do aluno e correção) achou a identidade "papiro e tinta" coerente, com problemas pontuais. No painel do aluno, as barras de C1 a C5 usavam as cores dos marcadores, que são de tipos de erro. No do professor, cada linha tinha um botão principal. Filtros e abas pareciam botões de ação. A página inicial repetia a marca e não mostrava o que o sistema faz.

As telas de notas (ADR 0072) também redefiniram as classes `.colunas` e `.chips`, o que mudou sem querer as barras e os filtros dos painéis.

## Decisão

1. **Cor das competências no painel:** todas em azul-egípcio. A mais fraca fica na cor da rubrica e mantém a etiqueta escrita.
2. **Um botão principal por área:** "Corrigir" e "Continuar", na lista do professor, viram secundários. "Criar atividade" continua principal.
3. **Filtros e abas:** os painéis usam o mesmo desenho das telas de notas, sem relevo. O relevo fica para as ações.
4. **Título:** o painel dos três perfis se chama "Painel", no lugar de "Olá, nome".
5. **Página inicial:** título "Redações corrigidas trecho por trecho", uma frase sobre o professor e o aluno, e ao lado uma folha de exemplo com marcadores e um comentário, feita com os componentes da correção. O texto da redação é inventado. O aviso de que a plataforma está em construção continua.
6. **Detalhes:** nos componentes alterados, espaçamentos em múltiplos de 4px e tamanhos de texto quase iguais unificados; algarismos de largura fixa nas notas; o ladrilho afunda ao passar o mouse, como os botões.

## Alternativas consideradas

- **Uma cor por competência, diferente das dos marcadores:** pediria cinco cores novas, com versão escura, para algo que o rótulo já diz.
- **Imagem ilustrativa na página inicial:** a folha marcada mostra o produto de verdade e não acrescenta arquivo.

## Consequências

- Revê o item 9 do ADR 0029 (página inicial) e os painéis do ADR 0059.
- O gráfico de notas do painel passa a usar a classe `.barras-notas`; `.colunas` fica só para a distribuição de notas.
- O nome da pessoa deixa de aparecer no título do painel.
- Falta a conferência com o NVDA (ADR 0016).

## Como medir (fitness functions)

- `tests/test_painel.py`: o título nos três perfis e o destaque só na competência mais fraca.
- `tests/test_smoke.py`: a folha de exemplo, com o tipo de cada marcação por extenso.
- `e2e/test_publico_e_denuncia.py` e `e2e/test_painel.py`: axe-core nas telas alteradas.
