# Revisão dos riscos aceitos (ADRs 0022 a 0024)

> **Decidido em 15/12/2026.** O Edwu aprovou a opção A dos três riscos abaixo, e o
> [ADR 0030](adr/0030-decisoes-dos-riscos-aceitos.md) registra e implementa as três. A
> tabela dos demais riscos segue como recomendação.

## Os três que pedem decisão

### 1. Sessão de 2 semanas (ADR 0022)

O que o ADR diz não corresponde ao comportamento. A tela de login tem a caixa "Lembrar de
Mim", desmarcada por padrão (padrão do allauth). Sem marcar, o cookie acaba quando o
navegador fecha; só marcando a sessão dura 2 semanas. Alguns navegadores restauram a sessão
ao reabrir, e fechar só a aba não encerra nada.

- **A. Tirar a caixa e limitar a sessão a 12 horas** (recomendada): a sessão acaba ao fechar
  o navegador e, de qualquer forma, depois de 12 horas. Custo: entrar uma vez por dia.
- B. Manter a caixa e reduzir "lembrar" de 2 semanas para 2 dias.
- C. Manter como está e só corrigir o texto do ADR.

### 2. Metadados (EXIF) nas imagens dos textos motivadores (ADR 0022)

- **A. Recodificar a imagem no envio, sem metadados** (recomendada): o Pillow já vem com o
  pikepdf. A orientação da foto é aplicada antes de apagar o EXIF. Custo: uma perda leve de
  qualidade em JPEG e um limite de pixels, para uma imagem gigante não derrubar o servidor.
- B. Apagar só os blocos de metadados, sem recodificar: sem perda, mas com código próprio
  para PNG, JPEG e WebP.
- C. Manter o risco.

### 3. Código da turma sem limite de tentativas (ADR 0022)

- **A. Limitar a 10 tentativas por hora por aluno** (recomendada), com o limitador que já é
  usado no canal de denúncia.
- B. Limitar também por IP: barra mais abusos, mas pode travar uma sala inteira.
- C. Manter o risco: são 32⁸ códigos, e o professor ainda precisa aprovar.

## Os demais

| Risco | ADR | Recomendação | Por quê |
|---|---|---|---|
| Imagem sem `sandbox` | 0022 | Manter | O tipo é conferido pelos bytes, há `nosniff` e a CSP agora bloqueia |
| CSP sem destino para os relatórios | 0022 | Encerrado | A CSP bloqueia e os E2E vigiam as violações. Sem endpoint, uma violação em produção só aparece no navegador de quem a sofre |
| Sanitizador sem isolamento de rede do sistema | 0023 | Rever no deploy | Depende de como o servidor roda |
| Turma com redações só é arquivada | 0023 | Manter | Preserva o histórico do aluno |
| PDF só como download | 0023 | Encerrado | O PDF.js já mostra o PDF na correção |
| `hash_conteudo` sem uso | 0023 | Manter | Custo desprezível |
| Correção antes do fim do prazo | 0023 e 0024 | Encerrado | Resolvido em 13/12 (RN10) |
| Sem HTMX e Alpine | 0024 | Manter | As telas funcionam com recarga |
| Muitos `redacao_pdf_acessado` | 0024 | Manter | A auditoria já expurga acessos antigos |
| PDF com fonte CJK | 0024 | Manter | Redações em português |
| Navegador sem destaque de ocorrências | 0024 | Manter | Afeta só o destaque, não a correção |
| Dependência de template não vista pelo import-linter | 0024 | Manter | Coberta pelos testes de tela |
| Marcador novo sem classe CSS | 0024 | Manter | Os tipos vêm de migração |
