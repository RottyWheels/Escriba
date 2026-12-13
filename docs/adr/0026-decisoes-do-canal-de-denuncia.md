# ADR 0026: Decisões de implementação do canal de denúncia e das páginas públicas

- **Status:** Aceita
- **Data:** 2026-12-13
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0005, 0007, 0011, 0017, 0018, 0020, 0022, 0025

## Contexto

O ADR 0020 pede um canal de denúncia e contato (ECA Digital, art. 28 a 30), páginas públicas de termos, privacidade e riscos, e uma avaliação de riscos com resumo público (RF36 e RF37). Na implementação, 12 escolhas foram feitas no código sem estarem escritas em nenhum ADR. Elas foram listadas para revisão, e o Edwu aprovou todas como estão implementadas em 2026-12-13.

## Decisão

As decisões abaixo valem como estão no código (decisão do Edwu, 2026-12-13).

**Módulo e tabela** (`src/escriba/denuncias/`)

- **Módulo e camada:** o canal é o módulo `denuncias`, na camada mais alta, logo abaixo de `config`. Ele lê a correção pelo `correcao.servicos` e usa o `PoliticaMixin` de `contas`. A tabela mantém o nome `nucleo_denuncia` do ADR 0018.
- **Protocolo:** 10 caracteres aleatórios, sem os que se confundem (0/O, 1/I/L).
- **Assuntos:** `violacao`, `acesso_aos_dados`, `exclusao_da_conta` e `outro`.
- **Status:** `aberta`, `em_analise` e `respondida`.
- **Quem envia:** `autor` (FK `SET_NULL`). `nome` e `email` só para quem não tem conta.
- **Conteúdo denunciado:** alvo polimórfico (tipo e id) e uma cópia do texto denunciado.
- **Demais campos:** relato, resposta, `respondida_por` e `respondida_em`.
- **CHECKs no banco:**
  - com conta, nome e email ficam vazios;
  - o alvo fica completo ou vazio;
  - `respondida` exige resposta e data;
  - tipo e status válidos;
  - limites de tamanho.
- **Limites:** relato e resposta com até 5.000 caracteres; nome com até 150.

**Regras** (`servicos.py`, `politicas.py`)

- **Contra spam:**
  - 5 envios por hora por IP, com o limitador do allauth (`ACCOUNT_RATE_LIMITS["denuncia"]`) no mesmo cache;
  - um campo-armadilha escondido: se vier preenchido, a tela mostra sucesso e não grava;
  - sem CAPTCHA.
- **O que se denuncia pelo sistema:** a correção inteira, pelo resultado do aluno autor, e não cada marcador. A denúncia guarda uma cópia do comentário geral e dos comentários dos marcadores, porque o administrador não vê correções. Quem não tem conta só relata, sem apontar um conteúdo.
- **Tratamento:** só o administrador lê a fila, marca "em análise" e responde. Responder encerra a denúncia, e a resposta não é editada nem reaberta. O professor nunca vê denúncias.
- **Email da resposta:**
  - assunto "[Escriba] Resposta à sua denúncia PROTOCOLO";
  - corpo com o protocolo e a resposta, sem o relato;
  - envio depois do commit;
  - destino: o email da conta ou o email informado;
  - conta excluída: sem email.
- **Retenção:** a denúncia continua guardada quando a conta de quem a enviou é excluída, só sem o vínculo. Nome e email de quem não tem conta ficam guardados. O prazo de retenção e o prazo de resposta ainda não estão definidos.

**Telas e páginas**

- **Depois de enviar:**
  - quem tem conta vai para a página da denúncia;
  - quem não tem volta ao formulário com o protocolo na mensagem.
- **Telas do administrador:**
  - em vez de "Suas denúncias", tem a fila: 50 por página, das mais novas para as mais antigas;
  - o painel só traz o link, sem contagem, porque `contas` não importa `denuncias`.
- **Páginas públicas:** `/termos/` trata só dos termos de uso, e a privacidade tem a página `/privacidade/`.
  - Termos, privacidade e `/seguranca-e-riscos/` são rascunhos marcados na própria página, escritos só com o que o sistema faz hoje, com links no rodapé.
  - A `VERSAO_TERMOS` continua `2026-12` até o texto final.
  - As páginas citam "servidor em São Paulo" e "serviço de envio de emails", sem nomear o fornecedor.
- **Avaliação de riscos:** fica em `docs/avaliacao-de-riscos.md`, com 9 riscos, cada um com probabilidade, impacto, mitigação e risco residual. O principal é o professor comentando textos de adolescentes, com risco residual médio. A avaliação registra como pendências a retenção, o prazo de resposta e o controlador dos dados.

## Consequências

**Positivas**

- O canal exigido pelo ECA Digital existe, também para responsáveis sem conta, com protocolo, resposta e auditoria.
- A denúncia guarda o conteúdo como estava, mesmo que o professor o mude depois.

**Riscos e limitações aceitos**

- Sem prazo de retenção nem prazo de resposta definidos.
- O limite por IP pode barrar uma escola inteira atrás do mesmo IP.
- Os textos legais são rascunhos até a revisão final.

**Fica para depois**

- Definir os prazos de retenção e de resposta.
- Versão final de termos, privacidade e avaliação de riscos, com nova `VERSAO_TERMOS`.
- Definir o controlador dos dados se o IFBA adotar o sistema, e refazer a avaliação de riscos com ele (ADR 0020).

## Referências

- Lista de decisões do canal de denúncia, aprovada pelo Edwu em 2026-12-13 (conversa do projeto).
- `docs/avaliacao-de-riscos.md`.

## Revisões

- 2026-12-13: pendências fechadas pelo Edwu. Denúncias e pedidos sobre dados são respondidos em até 15 dias (LGPD, art. 19). As denúncias ficam guardadas por 5 anos depois de respondidas, e a trilha de auditoria, que inclui as entradas na conta, por no mínimo 6 meses (Marco Civil da Internet, art. 15). O controlador dos dados é o responsável pelo projeto enquanto o Escriba for projeto pessoal; se uma escola adotar o sistema, ela passa a ser a controladora e ele, o operador. Ficam como pendência de implementação a exclusão das denúncias vencidas (hoje feita pelo administrador, sem tela própria), a limpeza da auditoria e o destaque na fila das denúncias perto do prazo. Os textos legais continuam rascunho (decisão do Edwu).
- 2026-12-13: as pendências de implementação foram resolvidas (decisão do Edwu, ADR 0028): `excluir_denuncias_vencidas` apaga as denúncias respondidas há mais de 5 anos, `expurgar_auditoria` apaga os registros de acesso com mais de 1 ano e os demais eventos com mais de 5 anos, e a fila ordena pelo prazo e destaca, em texto, as que vencem em até 5 dias e as vencidas. Os dois comandos rodam uma vez por dia, agendados no deploy.
