# ADR 0050: Rascunho automático e contador na redação

- **Status:** Aceita (o Edwu deixou as escolhas desta melhoria com Claude em 22/12/2026)
- **Data:** 2026-12-22
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0006, 0013, 0017, 0018, 0048

## Contexto

O texto digitado só existia na página. Se a aba fechasse ou a sessão terminasse (ela dura 12 horas) antes do envio, o aluno perdia o trabalho. A tela também não dizia o tamanho do texto, e a redação do ENEM tem limite de 30 linhas.

## Decisão

1. **Onde fica o rascunho:** no servidor (tabela `redacoes_rascunho`, um por aluno e atividade), não no navegador. Funciona em outro computador e não deixa o texto do aluno em máquina compartilhada.
2. **Quando salva:** 2 segundos depois da última tecla, no máximo a cada 10 segundos de escrita contínua, e ao esconder ou sair da página. Um botão "Salvar rascunho" funciona sem JavaScript.
3. **Recarregar a página:** o pedido da página nova pode chegar antes do salvamento. A aba guarda o resto no `sessionStorage`, que some quando ela fecha.
4. **Regras:** vale a mesma condição do envio (aluno aprovado, atividade aberta, correção não começada). O rascunho não muda a redação enviada; o professor e o administrador não o veem.
5. **Ao voltar:** o rascunho entra no campo com o aviso "ainda não enviado" e um botão para descartá-lo. A lista de atividades também avisa.
6. **Quando some:** no envio (em texto ou PDF), no descarte, quando o texto fica vazio ou igual ao enviado, na exclusão da conta, ou 30 dias depois do prazo, pelo comando `expurgar_rascunhos`. Entra no pacote de dados do atendimento ao titular e é citado na política de privacidade.
7. **Sessão encerrada:** a tela avisa, pede para não fechar a aba e oferece entrar de novo em outra; ao voltar, o salvamento continua. O pedido leva o id do autor, e o servidor o recusa se a conta aberta for outra.
8. **Várias abas ou aparelhos:** vale o último salvamento.
9. **Contador:** palavra é um trecho sem espaços com letra ou número. As linhas são uma estimativa de 70 caracteres por linha manuscrita, quebrando entre palavras, sem contar linhas em branco. Acima de 30 a tela avisa, mas não bloqueia o envio: é estimativa, e nem toda atividade é no formato do ENEM.
10. **Sem auditoria:** escrever o próprio rascunho não é um evento da trilha.

## Alternativas consideradas

- **Só `localStorage`.** Sobreviveria à sessão sem rede, mas deixaria o texto em computadores de escola e não seguiria o aluno.
- **Contar as linhas visíveis do campo.** Mudaria com a largura da tela.
- **Bloquear o envio acima de 30 linhas.** Uma estimativa não serve para recusar um trabalho no prazo.

## Consequências

- Mais um comando no agendamento diário do deploy.
- O que foi digitado depois do último salvamento se perde se o navegador for encerrado à força ou a rede cair e a aba fechar.
- A estimativa de linhas erra conforme a letra de cada um.
