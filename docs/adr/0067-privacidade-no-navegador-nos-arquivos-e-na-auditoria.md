# ADR 0067: Privacidade no navegador, nos arquivos e na auditoria

- **Status:** Proposta (o Edwu pediu as correções em 25/12/2026; as escolhas abaixo aguardam a revisão dele)
- **Data:** 2026-12-25
- **Tipo:** Privacidade e segurança
- **Decisões relacionadas:** ADR 0006, 0007, 0017, 0030, 0038, 0048, 0050, 0058

## Contexto

Uma revisão de segurança mostrou dados pessoais em lugares onde não deveriam estar: em arquivos enviados, no navegador de um computador compartilhado, em telas sem registro na auditoria, na exportação de dados e nas contas de exemplo do ambiente de teste.

## Decisão

| Onde | Regra |
|---|---|
| Páginas do sistema | `Cache-Control: private, no-store` em toda resposta que não define o próprio; os arquivos estáticos continuam em cache |
| Fim da sessão (sair, bloqueio, exclusão da conta) | a resposta leva `Clear-Site-Data: "storage"`; o botão Sair também apaga os textos guardados na aba e manda o que faltava salvar no rascunho |
| PDF enviado | saem os metadados de todos os objetos, o autor das anotações e, nas imagens JPEG, EXIF, XMP, IPTC, comentários, miniaturas e o que vier depois do fim da imagem; ficam o perfil de cores e a imagem sem recompressão |
| Imagem de texto motivador | só o perfil de cores e a transparência passam para o arquivo regravado |
| Auditoria | ler o resultado de uma redação conta como acesso do professor; toda tela do administrador com o cadastro de uma conta registra `conta_consultada` |
| Exportação de dados | o prazo estendido em atividade que ainda não começou sai sem o tema |
| `popular_dev` | sem DEBUG, `--senha` é obrigatória, diferente da padrão e dentro das regras de senha; quando informada, vale também para as contas de exemplo que já existem |

## Alternativas consideradas

- **`no-store` só para quem está logado:** deixaria de fora os formulários públicos, como o de denúncia, sem ganho que compense a condição.
- **Rasterizar o PDF:** tiraria todos os metadados, mas o texto deixaria de ser selecionável (ADR 0017).
- **Manter o nome do autor nas anotações:** ajudaria a saber quem comentou um PDF feito fora do sistema, mas é o nome de uma pessoa que ela não escolheu enviar.

## Consequências

- O botão Voltar pede a página de novo ao servidor, o que custa uma requisição.
- Os arquivos guardados antes desta mudança não são reprocessados.
- Continuam fora da limpeza: imagens escritas dentro do conteúdo da página (inline), metadados de imagens JPEG 2000 e os dados de quem assinou um PDF com assinatura digital.
- O texto guardado na aba permanece se a sessão vencer sem ninguém sair, até a aba ser fechada.
