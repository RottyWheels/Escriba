# ADR 0068: Proteção do cadastro e cota do banco de textos

- **Status:** Aceita (o Edwu aprovou as três decisões e as escolhas de implementação em 25/12/2026)
- **Data:** 2026-12-25
- **Tipo:** Segurança e privacidade
- **Decisões relacionadas:** ADR 0017 (substitui a revisão de 12/12 sobre a matrícula repetida), 0018, 0028, 0048, 0066

## Contexto

Uma revisão de segurança apontou três problemas: o cadastro dizia na tela que uma matrícula já tinha conta; uma conta sem email confirmado prendia a matrícula e o email para sempre; e um professor podia ocupar o disco sem limite no banco de textos motivadores.

## Decisão

1. **Matrícula ou SIAPE repetido não aparece na tela.** A resposta é a mesma de um cadastro aceito, a conta não passa a valer e a explicação vai por email.
2. **Conta que não confirma o email em 3 dias é apagada.**
3. **Cada professor tem cota de 200 textos motivadores e 500 MB de imagens.**

## Escolhas de implementação

- Para a tela e o login não revelarem nada, o cadastro repetido cria uma conta **sem matrícula**, que nunca recebe o link de confirmação. Tentar entrar com ela dá a mesma resposta de qualquer conta não confirmada.
- O aviso vai para o **endereço informado no cadastro**, não para o dono da matrícula, sem citar a matrícula nem o nome. Ele leva à página de contato e a um link assinado, válido por 3 dias, que apaga esse cadastro para a pessoa refazê-lo. Só o POST apaga, e só conta sem matrícula e não confirmada.
- O SIAPE repetido não avisa o administrador nem entra na fila de aprovação.
- Com o email já em uso, continua valendo o aviso de conta existente.
- A conta vencida é de aluno ou professor, nunca entrou e não tem nenhum email verificado. Vale também para professor já aprovado ou recusado. Ficam as contas excluídas (anonimizadas), as bloqueadas, as que têm turma e as de administrador.
- A exclusão é feita pelo comando `expurgar_contas_nao_confirmadas`, para agendar uma vez por dia, e aparece na situação do painel do administrador. Além disso, o cadastro apaga na hora a conta vencida que prende o email ou a matrícula informados.
- A exclusão fica na auditoria como `conta_excluida`, sem autor.
- O email de confirmação do cadastro avisa o prazo.
- A cota conta os textos do banco do professor e soma o tamanho das imagens, inclusive as das cópias. Ao trocar uma imagem, a antiga não conta. Os valores são constantes do código.

## Alternativas consideradas

- **Não criar conta nenhuma:** a tela ficava igual, mas a tentativa de entrar em seguida revelava que o cadastro não tinha valido.
- **Avisar o dono da matrícula:** permitiria mandar email a um terceiro sem que ele tenha pedido e deixaria sem explicação quem digitou o número errado.
- **Só apagar pelo comando agendado:** o ambiente sem agendamento continuaria com os dados presos.

## Consequências

**Positivas**

- A tela de cadastro não serve mais para saber quem tem conta.
- Um cadastro feito com dados de outra pessoa dura no máximo 3 dias.
- O espaço que um professor ocupa tem teto.

**Negativas**

- Quem controla o endereço informado ainda fica sabendo, pelo email, que o número está em uso. É um risco aceito: cada tentativa exige um email de verdade e respeita os limites de cadastro.
- Quem demorar mais de 3 dias para confirmar precisa se cadastrar de novo.
- Com os 200 textos todos em uso em atividades, o professor não consegue criar outro, porque texto em uso não se apaga; só uma mudança no código aumenta o limite.

## Como medir (fitness functions)

- `tests/test_autenticacao.py`, `tests/test_contas_nao_confirmadas.py` e `tests/test_cota_de_textos.py`.

## Revisões

- 2026-12-25: o ADR 0071 (proposto) acaba com o limite de 200 textos; a cota de 500 MB passa a somar as imagens dos textos em uso.
