# ADR 0059: Painéis interativos

- **Status:** Aceita (o Edwu aprovou o protótipo em 22/12/2026); as escolhas do item 6, feitas na implementação, foram aprovadas por ele em 23/12/2026
- **Data:** 2026-12-22
- **Tipo:** Interface
- **Decisões relacionadas:** ADR 0011, 0013, 0017, 0033, 0034, 0045, 0046, 0048

## Contexto

As páginas iniciais eram listas de links: nenhum número, nada para decidir ali e pouco retorno ao toque. O Edwu pediu um redesign mais interativo e aprovou um protótipo com os três painéis (administrador, professor e aluno).

## Decisão

1. **Administrador:** bloco "Precisa de você" com três cartões (professores pendentes e denúncias vencidas ou perto do prazo) que abrem na própria tela; aprovar e recusar professor ali mesmo, a recusa com confirmação; atalhos em cartões com contagem, agrupados em Pessoas, Atendimento e Sistema; busca "Ir para"; "Saúde do sistema" recolhível.
2. **Professor:** botões das ações comuns; "Precisa de você" com redações para corrigir (filtro por turma), pedidos de entrada (aprovar e recusar ali) e atividades que encerram em 7 dias; um cartão por turma com o código de entrada e, função nova, a barra de quantos alunos enviaram a última atividade.
3. **Aluno:** a próxima entrega em destaque; redações em abas (para fazer, em correção, corrigidas); gráfico das notas em que cada barra mostra as cinco competências; pedido de entrada em outra turma sem sair do painel.
4. **Sem mudar as regras:** o painel usa as mesmas telas de decisão, políticas e escopos; só o destino depois de decidir muda. A barra de entregas é só a contagem, sem nomes. "Para corrigir" lista o que já pode ser corrigido (RN10, com o prazo de cada aluno do ADR 0058, e as reescritas).
5. **Técnica:** continua em templates do Django, com um JavaScript próprio pequeno (`static/js/contas/painel.js`) e sem textos nele. A CSP não muda: sem script nem estilo inline; as barras são SVG. Sem JavaScript, tudo aparece aberto e os controles levam ao bloco da página. Como o painel fica em `contas`, os módulos `redacoes` e `correcao` registram os dados deles no `nucleo` (o mesmo desenho dos contadores do ADR 0048), e as camadas do ADR 0011 continuam valendo.
6. **Escolhas da implementação, fora do protótipo:**
   - Professor e aluno mantêm no rodapé do painel a linha "Sua conta" (email, senha, excluir conta, denúncias), porque email, excluir conta e denúncias não estão em "Minha conta".
   - O atalho "Criar atividade" volta ao painel do professor (continua fora do menu, ADR 0034).
   - A lista a corrigir mostra as 20 mais antigas; o resto fica em "Redações recebidas".
   - O gráfico mostra as 6 últimas redações corrigidas; a evolução completa continua na tela do ADR 0045.
   - O cartão da turma mostra também o tema da atividade contada na barra.
   - O cartão do rascunho mostra quando foi salvo, sem a contagem de linhas do protótipo.

## Alternativas consideradas

- **HTMX ou Alpine para abrir e filtrar.** Para abrir, filtrar e buscar no que já está na página, um arquivo pequeno basta e não traz dependência nem pede `unsafe-eval`.
- **Uma tela por pendência, como antes.** Obriga a sair do painel para cada decisão.

## Consequências

- A página inicial faz mais consultas, proporcionais ao número de turmas do professor.
- Há mais uma via para aprovar professor e aluno; as duas passam pela mesma view.
- Falta a conferência com o NVDA (ADR 0016).

## Como medir (fitness functions)

- Testes do que cada perfil vê no painel, sem dados de outra turma ou de colega.
- E2E dos três painéis, com axe-core, a vigia da CSP e a largura de celular.

## Revisões

- 2026-12-22: criado.
- 2026-12-25: o ADR 0073 muda o título, os filtros, a cor das competências e o botão das linhas.
