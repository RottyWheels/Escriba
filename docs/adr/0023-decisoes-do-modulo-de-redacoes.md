# ADR 0023: Decisões de implementação do módulo de redações

- **Status:** Aceita
- **Data:** 2026-12-13
- **Tipo:** Implementação
- **Decisões relacionadas:** ADR 0007, 0011, 0016, 0017, 0018, 0020, 0022

## Contexto

O módulo de redações (envio em texto e em PDF, RF15 a RF19 e RF31) foi implementado a partir dos ADRs 0017 e 0018. Pelo caminho, algumas escolhas foram feitas no código sem estarem escritas em nenhum ADR: números da sanitização dos PDFs, ações removidas a mais, colunas e restrições extras, auditoria, rotas e telas. Elas foram listadas para revisão, e o Edwu aprovou todas como estão implementadas em 2026-12-13.

## Decisão

As decisões abaixo valem como estão no código (decisão do Edwu, 2026-12-13).

**PDF e sanitização** (`src/escriba/redacoes/pdf.py`, `src/escriba/redacoes/_sanitizador.py`)

- Até 10 páginas por PDF.
- Limites do processo filho:
  - 20 s de relógio e 15 s de CPU;
  - 768 MiB de espaço de endereçamento;
  - 64 arquivos abertos;
  - nenhum arquivo gravado e sem core dump.
- "Sem rede" quer dizer:
  - o processo roda com `python -I -B`, num script sem Django;
  - o ambiente vem vazio (sem segredos nem acesso ao banco);
  - o socket é desligado dentro do Python.

  Não há isolamento de rede pelo sistema operacional.
- Além da lista do ADR 0017, saem:
  - as ações `GoToR`, `GoToE`, `RichMediaExecute`, `ResetForm`, `Rendition`, `Sound` e `Movie`;
  - as anotações de anexo, som, vídeo, tela, RichMedia e 3D.

  Links internos (`GoTo` e `Named`) ficam.
- Os metadados do documento (`/Info` e XMP) são apagados.
- PDF com senha de abertura é recusado. O que só tem senha de dono é salvo sem criptografia.
- A assinatura `%PDF-` é exigida no byte 0. PDF sem páginas é recusado.
- O limite de 10 MB vale para o arquivo enviado. A versão sanitizada é guardada como sair.
- O pikepdf entra como `>=10.18,<10.19`, com a versão travada no `uv.lock`. Traz junto o lxml e o Pillow.

**Modelo e banco** (`src/escriba/redacoes/models.py`, migração `0002`)

- As FKs de aluno, atividade e turma são `PROTECT`:
  - a conta do aluno só sai pelo gancho de exclusão, que apaga também os PDFs;
  - turma com redações não é excluída, só arquivada.
- No envio em PDF, o texto fica nulo. Texto vazio é recusado.
- Colunas do PDF: `pdf_nome` (100 caracteres), `pdf_tamanho` e `pdf_paginas`. O nome original do arquivo não é guardado.
- `hash_conteudo` é o SHA-256 em hexadecimal do texto (UTF-8, NFC) ou do PDF sanitizado. Ainda não é usado para deduplicar.
- CHECKs a mais:
  - `formato` e `status` válidos;
  - `primeiro_envio_em <= enviado_em`;
  - `pdf_paginas >= 1`.
- O gatilho do conteúdo congelado também torna aluno, atividade, turma e primeiro envio imutáveis, em qualquer status. O conteúdo congelado inclui `enviado_em`. Continuam dois gatilhos no sistema.
- Rótulos de status:
  - "Aguardando correção";
  - "Em correção";
  - "Corrigida";
  - "Não enviada", para a atividade sem envio.

**Serviços e políticas** (`src/escriba/redacoes/servicos.py`, `src/escriba/redacoes/politicas.py`)

- O texto é guardado:
  - com quebras de linha `\n`;
  - em NFC;
  - sem espaços nas pontas.
- A trava é na linha da redação. Dois primeiros envios simultâneos viram criação e edição.
- O aluno que trocou de turma edita a redação se a atividade também for da turma nova. A turma gravada não muda.
- Enviar e editar não geram evento de auditoria.
- `pode_corrigir` é do professor aprovado e atual da turma gravada, sem olhar prazo nem status; o módulo de correção decide o resto.
- O aluno vê todas as próprias redações, mesmo depois de sair da turma.
- Auditoria:
  - `redacao_acessada`, quando o professor abre a redação; a lista e o aluno não geram evento;
  - `redacao_pdf_acessado`, em todo download do PDF, de quem quer que seja.
- `atividades.servicos` expõe `atividades_visiveis_para(user)`.

**Telas e rotas** (`src/escriba/redacoes/views.py`, `urls.py`, `formularios.py`, templates)

- A lista de atividades do aluno passa para o módulo de redações (`redacoes:minhas_atividades`, no mesmo endereço `/minhas-atividades/`). Assim o módulo de atividades não depende do de cima.
- Rotas:
  - `/atividades/<id>/redacao/`;
  - `/minhas-redacoes/`;
  - `/redacoes/`;
  - `/redacoes/<id>/`;
  - `/redacoes/<id>/pdf/`.

  O menu ganha "Redações" para aluno e professor.
- Um formulário só, com a escolha do formato e os dois campos, sem JavaScript.
- O PDF é servido como download, com o nome `redacao.pdf`. A visualização vem pelo PDF.js no módulo de correção.
- Códigos de resposta:
  - prazo encerrado ou correção começada dão 403;
  - aluno sem turma aprovada ou atividade de outra turma dão 404;
  - pedir o PDF de uma redação em texto dá 404.
- Depois do envio, o aluno vai para a página da redação, que mostra "Editar envio" enquanto for possível.
- Lista do professor (RF19):
  - mostra aluno, atividade, turma, último e primeiro envio e status;
  - filtra por `?atividade=`;
  - ordena pelo prazo mais recente e depois pelo nome do aluno.

## Consequências

**Positivas**

- As escolhas do módulo estão escritas, com dono e data, e cobertas pelos testes de sanitização, do gatilho, dos serviços, das telas e da matriz de autorização.

**Riscos aceitos de propósito**

- **Rede sem isolamento do sistema:** uma falha explorável no pikepdf ou no qpdf ainda poderia abrir conexão por código nativo. Ela continua presa ao processo filho, sem segredos e com os recursos limitados.
- **Correção antes do fim do prazo:** como `pode_corrigir` não olha o prazo, o professor pode começar a correção com a atividade aberta, e isso congela o texto do aluno. Diverge da RN10 do documento de requisitos; o módulo de correção precisa tratar isso.
- **Turma com redações só pode ser arquivada:** mesmo sem alunos, a turma não é excluída, porque as redações guardam a turma do primeiro envio.
- **PDF só como download:** até o PDF.js chegar com o módulo de correção, o PDF não abre no navegador.
- **`hash_conteudo` sem uso:** a coluna é preenchida, mas ainda não serve para nada.

**Fica para depois**

- Isolamento de rede pelo sistema operacional (bubblewrap, unshare ou contêiner próprio).
- Uso do `hash_conteudo`.
- Visualização do PDF com o PDF.js (módulo de correção).

## Referências

- Lista de decisões do módulo de redações, aprovada pelo Edwu em 2026-12-13 (conversa do projeto).

## Revisões

- 2026-12-13: a correção só começa depois do prazo da atividade (RN10), por decisão do Edwu. `pode_corrigir` passa a exigir o prazo encerrado, e o risco aceito "Correção antes do fim do prazo" deixa de valer. Antes do prazo, o professor da turma continua vendo a redação; só as ações de correção ficam bloqueadas (ADR 0024).
