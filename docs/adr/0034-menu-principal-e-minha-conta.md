# ADR 0034: Menu principal e "Minha conta"

- **Status:** Aceita (aprovada pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0005, 0016, 0017, 0022, 0029, 0033

## Contexto

A navegação principal misturava destinos (Painel, Atividades, Redações), uma ação (Criar atividade) e itens de conta (Senha, Verificação em duas etapas, Sair), e Turmas não aparecia. O problema foi levantado numa crítica de design, e a organização abaixo foi mostrada ao Edwu e aprovada antes da implementação.

## Decisão

**A barra tem só os destinos de trabalho.** Professor aprovado: Turmas, Atividades e Redações. Aluno: Atividades e Redações. Administrador: Painel.

**O resto fica em "Minha conta".** Painel (para professor e aluno), Senha, Verificação em duas etapas (menos para o aluno) e Sair. Para quem entrou, o logo também leva ao Painel.

**"Criar atividade" sai do menu.** O atalho do RF11 é o botão principal no topo da lista de Atividades, que já existia (ADR 0029). Este ADR revê, só nesse ponto, o ADR 0022, que punha "Criar atividade" no menu do professor.

**Como abre.** A partir de 768 px, "Minha conta" é um `<details>` nativo, sem JavaScript nem exceção na CSP (ADR 0017). Abaixo de 768 px não há menu dentro de menu: os mesmos itens aparecem agrupados, sob o título "Minha conta", dentro do botão "Menu" do ADR 0033.

## Consequências

**Positivas**
- A barra cai de até oito itens para até quatro, e Turmas fica a um clique.

**Negativas**
- Criar uma atividade, trocar a senha e sair pedem um clique a mais no desktop.
- O `<details>` não fecha sozinho com Esc nem com um clique fora; fecha pelo próprio botão ou ao trocar de página.
- Os itens da conta estão duas vezes no HTML, e o CSS mostra uma conforme a largura. A lista vem de um único template (`componentes/_itens_da_conta.html`).

## Como medir

- `tests/test_navegacao.py`: os itens da barra e de "Minha conta" para cada perfil.
- `e2e/test_responsividade.py`: o menu da conta no desktop e o grupo dentro do "Menu" no celular, os dois com o axe.
