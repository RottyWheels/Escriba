# ADR 0069: Planilha, fila de professores, envio trocado, ações no PDF e auditoria de downloads

- **Status:** Proposta (o Edwu pediu as correções em 25/12/2026; as escolhas abaixo aguardam a revisão dele)
- **Data:** 2026-12-25
- **Tipo:** Segurança
- **Decisões relacionadas:** ADR 0007, 0017, 0047, 0056, 0067, 0068

## Contexto

Restavam apontamentos de gravidade baixa da revisão de segurança, todos fora do escopo do deploy.

## Decisão

1. **Planilha de notas:** caracteres que não cabem em XML saem do arquivo e a sequência `_xHHHH_`, que o Excel decodifica, é escapada.
2. **Nome e matrícula:** o nome não pode ter caractere de controle nem começar como fórmula (`=`, `+`, `-`, `@`), e a matrícula ou o SIAPE não pode ter `@`. Vale no cadastro e na correção feita pelo administrador, só para o campo que mudar.
3. **Busca do atendimento:** o email é procurado antes da matrícula.
4. **Fila de professores:** o professor só entra na fila, e os administradores só são avisados, depois de o email ser confirmado. A lista tem 25 por página e o painel mostra os 25 mais antigos, com o total.
5. **Envio trocado:** a marcação e as notas levam o hash do envio que o professor leu; se o aluno trocou o envio, nada é gravado e a tela pede para conferir.
6. **Ações no PDF:** ficam só as de navegação dentro do documento (`GoTo`, e `Named` de virar página). Todo o resto sai.
7. **Contadores de limite:** o cache guarda até 100.000 entradas.
8. **Download de PDF:** limite de 600 por hora por usuário, e downloads repetidos da mesma pessoa e redação em 5 minutos geram um só evento na auditoria (antes, um por download).

## Consequências

- PDFs já guardados não são sanitizados de novo. Como o sistema ainda não tem deploy, só há dados de teste.
- A auditoria deixa de contar quantas vezes o PDF foi baixado dentro da janela.

## Falha conhecida no Pillow (CVE-2026-137940)

Em 25/12/2026 o PyPI não tinha versão corrigida (a mais nova é a 13.0.0, que é afetada). A falha está na divisão inteira do `ImageMath`, que o Escriba não usa: o código só usa `Image` e `ImageOps`. Atualizar quando sair a versão corrigida.
