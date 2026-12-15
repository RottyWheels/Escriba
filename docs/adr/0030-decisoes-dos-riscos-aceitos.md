# ADR 0030: Revisão de três riscos aceitos e correção de dados da conta

- **Status:** Aceita
- **Data:** 2026-12-15
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0017, 0018, 0020, 0022, 0026

## Contexto

O ADR 0022 aceitou três riscos até o primeiro usuário real: a sessão de 2 semanas, as imagens com metadados (EXIF) e o código da turma sem limite de tentativas. A revisão em `docs/revisao-dos-riscos-aceitos.md` mostrou que o ADR descrevia a sessão de forma imprecisa: a tela de login tinha a caixa "Lembrar de Mim", desmarcada por padrão, e as 2 semanas só valiam com ela marcada. A mesma revisão achou uma lacuna na LGPD (art. 18, III): ninguém conseguia corrigir o nome ou a matrícula de uma conta, nem o administrador. O Edwu aprovou as recomendações em 2026-12-15.

## Decisão

1. **Sessão.** Sem a caixa "Lembrar de Mim" (`ACCOUNT_SESSION_REMEMBER = False`) e com sessão de no máximo 12 horas (`SESSION_COOKIE_AGE`). A sessão acaba ao fechar o navegador e, de qualquer forma, 12 horas depois do login. Substitui o trecho do ADR 0022 sobre a sessão de 2 semanas.
2. **Imagens.** O envio de imagem de texto motivador regrava o arquivo com o Pillow, sem metadados (EXIF, XMP, comentários). A orientação do EXIF é aplicada nos pixels antes, para a imagem não girar. JPEG e WebP saem com qualidade 90. O tipo continua conferido pelos primeiros bytes. Imagem que o Pillow não abre, ou que passa do limite de pixels da biblioteca, é recusada com a mensagem "Não foi possível ler a imagem". WebP animado vira imagem parada. O Pillow passa a ser dependência direta (já vinha com o pikepdf).
3. **Código da turma.** No máximo 10 tentativas por hora por aluno (`ACCOUNT_RATE_LIMITS["turma_codigo"]`, o limitador do allauth já usado no canal de denúncia, no cache do PostgreSQL). Conta toda tentativa, certa ou errada. Não há limite por IP, para uma sala inteira atrás do mesmo IP não travar.
4. **Correção de dados.** O administrador corrige o nome e a matrícula (SIAPE) de um aluno ou professor a pedido dele, em `administracao/dados/<id>/corrigir/`, depois de reautenticar, pela mesma tela do atendimento a pedidos (RF36). A matrícula segue as regras do cadastro (não vazia, única, normalizada). O email a pessoa troca sozinha, com verificação. Cada correção gera o evento de auditoria `dados_corrigidos`, com só os campos que mudaram (sem os valores). Correção sem mudança não gera evento. A confirmação de identidade de quem pede continua feita fora do sistema.

## Consequências

**Positivas**

- Num computador de laboratório, a conta esquecida aberta deixa de valer depois de 12 horas ou do fechamento do navegador.
- A localização de onde uma foto foi tirada não fica mais guardada nem é servida junto com o texto motivador.
- Adivinhar o código de uma turma deixa de ser viável: 10 tentativas por hora contra 32⁸ códigos.
- O direito de correção da LGPD passa a ter um caminho.

**Negativas**

- Todo mundo entra de novo uma vez por dia.
- Imagem JPEG ou WebP sofre uma perda leve de qualidade, e a imagem guardada não é mais byte a byte a que foi enviada.
- O aluno que errar o código 10 vezes espera até 1 hora, e quem digita o código certo logo depois também espera.

**Riscos e limitações aceitos**

- A decodificação de uma imagem gigante usa memória do servidor; o limite de 5 MB do arquivo e o limite de pixels do Pillow seguram o pior caso.
- Sem limite por IP, quem tem muitas contas pode tentar mais códigos (10 por conta por hora). O professor ainda precisa aprovar a entrada.
- A correção é feita pelo administrador a pedido; não há tela para o próprio usuário mudar nome e matrícula.

## Como medir (fitness functions)

- `tests/test_autenticacao.py`: a tela de login não tem a caixa e a sessão tem 12 horas e acaba ao fechar o navegador.
- `tests/test_servicos_atividades.py`: a imagem guardada não tem EXIF, mantém o formato, gira pela orientação e a imagem que não abre é recusada.
- `tests/test_telas_contas.py`: o 11º pedido de turma em uma hora é barrado, e o limite é por aluno.
- `tests/test_atendimento.py` e a matriz de autorização: a correção exige administrador reautenticado, recusa matrícula repetida e grava só os campos na auditoria.

## Referências

- `docs/revisao-dos-riscos-aceitos.md`.
- Aprovação do Edwu na conversa do projeto, em 2026-12-15.
