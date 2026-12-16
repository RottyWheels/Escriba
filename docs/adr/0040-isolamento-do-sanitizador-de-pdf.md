# ADR 0040: Isolamento do sanitizador de PDF em container separado

- **Status:** Aceita (aprovada pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Segurança
- **Decisões relacionadas:** ADR 0001, 0015, 0017, 0023, 0024, 0031

## Contexto

O PDF enviado não é confiável. Hoje `redacoes/pdf.py` roda a sanitização (`_sanitizador.py`) e o desenho das marcações (`_desenhador.py`) num subprocesso Python com `-I -B`, ambiente vazio, limites de CPU, memória e arquivos, tempo limite de 20 s e o socket desligado dentro do Python (ADR 0017 e 0023). Isso não é isolamento do sistema: uma falha explorável no pikepdf ou no qpdf (código nativo) ainda poderia abrir conexões de rede, rodar com o mesmo usuário do site e ler os arquivos que o site lê, como os PDFs de outros alunos e os segredos do ambiente de arquivos. A revisão externa do checklist de deploy apontou a falta de um sandbox de sistema, e o ADR 0031 deixou o isolamento de rede do sanitizador para o deploy.

Foram comparadas quatro opções para um Lightsail pequeno (ADR 0015):

- **A. Manter como está:** custo zero, mas o risco acima continua.
- **B. bubblewrap ou nsjail no container do site:** exige namespaces de usuário, que o seccomp padrão do Docker bloqueia. Liberar enfraquece o container inteiro.
- **C. Seccomp e Landlock aplicados pelo próprio filho:** sem container novo e sem custo de memória, mas depende do kernel do host, da arquitetura e de código ctypes próprio.
- **D. Container separado só para o sanitizador:** isola rede e arquivos com recursos nativos do Docker.

## Decisão

Opção **D**. No deploy, o sanitizador e o desenhador rodam num serviço próprio do compose:

1. **Rede.** O serviço fica só numa rede interna (`internal: true`), sem saída para a internet. Só o container do site o alcança.
2. **Arquivos e segredos.** Sem volumes e sem variáveis de ambiente do site. Recebe o PDF na requisição e devolve o resultado na resposta; nada é guardado. Sistema de arquivos `read_only`, com `tmpfs` pequeno se for preciso.
3. **Privilégios.** Usuário sem privilégios, `cap_drop: ALL`, `no-new-privileges` e o seccomp padrão do Docker.
4. **Recursos.** Limites do container de memória, CPU e número de processos (`pids_limit`), além dos limites de hoje.
5. **Por PDF.** Dentro do serviço, cada PDF continua num subprocesso com `-I -B`, ambiente vazio e os limites de CPU, memória e tempo de hoje.
6. **Chamada.** O site chama o serviço por HTTP interno, com um token compartilhado, e aplica o tempo limite do lado dele. As regras de negócio (tamanho, assinatura, número de páginas, erros) seguem em `pdf.py`, com os mesmos códigos de erro.
7. **Dev e CI.** Sem o endereço do serviço configurado, `pdf.py` continua usando o subprocesso local de hoje, para os testes e o desenvolvimento não dependerem de um segundo container.
8. **Imagem.** Só as dependências do sanitizador (pikepdf), sem Django, fixada por digest como as demais.

Esta decisão não implementa o código: a implementação entra na etapa de deploy.

## Consequências

**Positivas**
- Uma falha no parser fica presa num container sem rede, sem arquivos do site e sem segredos.
- Usa recursos do Docker, fáceis de auditar e que não dependem de recurso do kernel do host.
- O mesmo isolamento vale para o PDF marcado (RF33).

**Negativas**
- Mais um serviço e uma imagem para manter e atualizar (uns 50 a 100 MB de RAM).
- Mais uma peça no compose de produção, com token e tempo limite para configurar e monitorar.
- Há dois caminhos de código (serviço e subprocesso local), e os testes precisam cobrir os dois.
- O container é de longa duração, então o isolamento entre um PDF e o seguinte vem do subprocesso por requisição e dos limites, não de um container novo por arquivo.

## Alternativas consideradas

A, B e C, descritas no contexto. C fica como alternativa se o servidor for tão pequeno que o container extra não caiba.
