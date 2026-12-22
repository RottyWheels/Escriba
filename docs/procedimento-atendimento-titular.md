# Procedimento de atendimento ao titular de dados

**Status:** aprovado pelo Edwu (ADR 0039); falta a revisão jurídica. Não é parecer jurídico.

Este procedimento diz como o Escriba atende um pedido de uma pessoa sobre os próprios dados: acesso, correção ou exclusão (LGPD, art. 18; ECA Digital, arts. 28 a 30). Ele vale para o aluno, o professor e o responsável por um aluno. Parte do que já existe no sistema (RF36, ADR 0031) e do que o ADR 0037 decidiu sobre identidade e prazo. Quem atende é o administrador (hoje, o Edwu), que no texto aparece como **atendente**.

## 1. Quem pode pedir

| Quem pede | Pode pedir | Identidade confirmada por |
| --- | --- | --- |
| Titular com conta (aluno ou professor) | Acesso, correção, exclusão | O email da conta (passo 3A) |
| Responsável por um aluno, com ou sem conta | Acesso ou exclusão da conta do aluno | O professor da turma do aluno (passo 3B) |
| Outra pessoa | Nada: o pedido é recusado (passo 6) | — |

O aluno tem de 12 a 17 anos na maior parte dos casos. Por isso o pedido de um responsável nunca é atendido só pela palavra dele (ADR 0020 e 0037).

## 2. Receber e registrar o pedido

1. **O canal é o canal de denúncia e contato**, com o tipo "Pedido de acesso aos dados", "Pedido de exclusão da conta" ou "Outro assunto" (para correção). Ele gera um protocolo, mostra o prazo e deixa o registro na auditoria.
2. **Pedido que chegar por email** (o contato público é o email do controlador, ADR 0037): o atendente responde em até 3 dias dizendo para abrir o pedido pelo canal, que funciona sem conta, e passa o protocolo. O prazo de 15 dias conta da data em que o email chegou, não da data do protocolo.
3. **Pedido por outro meio** (bilhete, conversa com o professor): o professor que recebeu orienta a pessoa a usar o canal ou repassa o email de contato. O professor não entrega nem apaga dado nenhum.
4. O atendente abre a denúncia na fila e a marca "Em análise". A partir daí abre a **ficha do atendimento** (passo 5).

**Prazo:** 15 dias corridos a partir do recebimento (LGPD, art. 19). Marcar "Em análise" não suspende o prazo, como na fila de denúncias (ADR 0028).

## 3. Confirmar quem pede

Nada é exportado, corrigido ou apagado antes da confirmação. O atendente pede a confirmação em até 3 dias do recebimento.

### 3A. Titular com conta

1. Conferir se o email do pedido é o mesmo da conta. Se o pedido foi enviado com a pessoa logada pelo canal, ela já está autenticada e o email é o da conta.
2. **Pedido de acesso ou de correção feito logado:** a identidade está confirmada.
3. **Pedido de exclusão, ou qualquer pedido feito sem login:** o atendente escreve para o **email da conta** (nunca para um email só informado no pedido) com o protocolo e a pergunta "Você pediu isto? Responda confirmando". A pessoa responde desse mesmo endereço. Só então o atendente segue.
4. Para a exclusão, a mensagem avisa que ela é definitiva (aluno apagado, professor anonimizado) e sugere pedir antes uma cópia dos dados.
5. Se a pessoa não responde até o **10º dia**, o atendente envia um lembrete. Sem resposta até o 15º dia, o pedido é encerrado como "não confirmado" e a pessoa pode pedir de novo.

### 3B. Responsável por um aluno

1. O pedido traz o nome e o email do responsável, o nome do aluno e a turma. O atendente localiza o aluno pelo email ou pela matrícula e vê os professores das turmas dele (aprovados); com mais de um, basta a confirmação de um.
2. O atendente escreve ao **email da conta do professor** com o protocolo, o nome do responsável e o email que ele informou. A mensagem **não diz o que o responsável pediu**, só que há um pedido sobre um aluno da turma, e pergunta: "Você conhece esta pessoa como responsável por este aluno, e este email é dela?"
3. O professor responde desse mesmo endereço. Vale a resposta "sim" ou "não" com a identificação do aluno. O professor não envia dados do aluno nem do responsável.
4. Com o "sim", o atendente trata o email informado como o do responsável e responde a ele. Com o "não", ou sem resposta, o pedido é recusado como "vínculo não confirmado", e o responsável é orientado a falar com a escola.
5. **Avisar o aluno.** Quando o aluno tem conta, o atendente avisa, no email da conta, que um responsável pediu acesso ou exclusão. Isso respeita a transparência com o adolescente e dá a ele a chance de dizer que o pedido não é legítimo. Só se deixa de avisar quando o professor indicar risco para o aluno; esse motivo vai para a ficha.
6. Se o professor da turma saiu da conta (anonimizado), a turma foi arquivada ou há dúvida sobre quem confirma, o atendente não decide sozinho: a confirmação passa a ser feita pela escola, e o pedido vai para o passo 7.

### 3C. Sinais de fraude

Em qualquer caso, o atendente **para e não entrega nada** se: o email do pedido não é o da conta e a pessoa não consegue responder pelo email da conta; o professor nega o vínculo; o pedido chega com pressa ou ameaça; ou o pedido de exclusão vem logo depois de uma denúncia sobre a mesma conta. Ele registra o motivo na ficha e avisa o email da conta de que houve um pedido que não foi atendido.

## 4. Atender

O atendimento usa as telas de Atendimento a pedidos de dados (só o administrador, depois de reautenticar).

- **Acesso.** Exportar o ZIP da conta (`dados.json`, PDFs e imagens). Cada exportação registra o evento `dados_exportados` na auditoria, com ids. O atendente compacta o ZIP com senha e envia ao endereço **confirmado** (email da conta, ou email do responsável confirmado pelo professor). A senha vai numa mensagem separada, e para o responsável ela vai pelo professor, em pessoa.
- **Correção.** Corrigir nome ou matrícula pela tela de correção (ADR 0030), conferindo o documento que a pessoa informar. Outros dados o próprio titular corrige nas telas do sistema.
- **Exclusão.** Digitar o email da conta na confirmação. O aluno é apagado com redações e correções; o professor é anonimizado e as turmas são arquivadas; o nome e o email são copiados para denúncias ainda sem resposta, para a resposta chegar. O evento `conta_excluida` fica na auditoria.
- **O que não sai com a exclusão:** a trilha de auditoria (só ids) pelos prazos do ADR 0028; as denúncias, por 5 anos depois de respondidas; e as cópias de segurança, por até 30 dias (ADR 0037). A resposta diz isso, em frases simples.

## 5. Ficha e justificativa do atendente

Para cada pedido o atendente preenche a ficha abaixo e a guarda **na resposta da denúncia**, sem dado pessoal além do protocolo e dos ids. Ela é a evidência de autorização e a justificativa.

```
Protocolo: ____
Recebido em: __/__/____   Prazo final: __/__/____
Tipo: acesso | correção | exclusão
Quem pediu: titular | responsável
Identidade confirmada: não | sim, pelo email da conta | sim, pelo professor (id ___)
Confirmada em: __/__/____ (a resposta fica guardada no email do atendente, no protocolo)
Aluno avisado: sim | não (motivo: ___)
Decisão: atendido | atendido em parte | recusado
Motivo (se em parte ou recusado): ____
O que foi feito: exportação ZIP | correção de ___ | exclusão
Respondido em: __/__/____   Atendente: ____
```

- A decisão de **recusar ou atender em parte** exige o motivo, escolhido entre: identidade não confirmada, vínculo não confirmado, dado que a lei manda guardar (auditoria, denúncia), dado de outra pessoa, pedido que não é sobre dados da pessoa.
- O texto da resposta que a pessoa lê traz o protocolo, o que foi feito ou o motivo da recusa e o aviso de que ela pode reclamar à ANPD.
- As respostas de confirmação (do titular e do professor) ficam no email do atendente, ligadas ao protocolo, pelo mesmo prazo da denúncia (5 anos depois de respondida), e depois são apagadas.

## 6. Recusar

Recusa-se quando a identidade ou o vínculo não são confirmados, quando quem pede não é o titular nem o responsável do aluno, ou quando o pedido é de dado que não existe no sistema. A recusa é sempre respondida, com o motivo e com a informação de que a pessoa pode pedir de novo com a confirmação, ou procurar a ANPD.

## 7. Prazo e escalonamento

| Dia | O que acontece |
| --- | --- |
| 1 a 3 | Pedido registrado e pedido de confirmação enviado |
| 5 | Sem resposta de confirmação: um lembrete |
| 10 | A fila destaca "Vence em N dias" (ADR 0028). O atendente confere a ficha e o que falta |
| 15 | Resposta final enviada. Mesmo sem confirmação, o pedido recebe resposta: "não confirmado" |
| Depois do 15 | Pedido vencido: o atendente responde no mesmo dia, explica o atraso, registra o atraso na ficha e procura a causa |

- **Hoje há um só atendente.** Se ele ficar fora por mais de 5 dias, deve antes designar outro administrador de confiança para a fila (a conta de administrador exige MFA, ADR 0017).
- **Se uma escola adotar o Escriba,** ela passa a ser a controladora (ADR 0020): o encarregado dela assume o atendimento e este procedimento deve ser refeito com o jurídico dela.
- **Reclamação à ANPD, ou pedido do responsável legal da escola:** o atendente reúne a ficha e as respostas do protocolo, sem apagar nada, e responde por escrito.

## 8. Revisão

O procedimento é revisto a cada mudança nas telas de atendimento, na política de privacidade ou nos prazos, e antes do primeiro usuário real. As mudanças no sistema que ele pede estão listadas abaixo, e nada delas foi implementado.

## Mudanças pedidas ao sistema (só listadas)

1. **Ficha interna** na denúncia: campos de identidade confirmada, quem confirmou, aluno avisado, decisão e motivo, **não visíveis a quem enviou**, guardados pelo mesmo prazo da denúncia. Hoje a ficha vai na resposta, que quem enviou lê.
2. **Abrir o pedido em nome da pessoa**, para o atendente registrar um pedido recebido por email sem pedir que ela o repita.
3. **Email de confirmação pelo sistema**, com um código de uso único, em vez da resposta por email, para o titular e para o professor.
4. **Tela para o professor** confirmar o vínculo do responsável, sem dado do aluno além do nome.
5. **Aviso diário por email ao administrador** com os pedidos que vencem em até 5 dias ou já venceram (junto do agendamento do deploy, ADR 0028).
6. **Entrega por link temporário** do ZIP, em vez de anexo por email, quando houver servidor de produção.
7. **Segundo administrador** com acesso à fila, para ausências.
