# ADR 0054: Níveis de desempenho e motivos de nota zero na correção

- **Status:** Aceita (o Edwu pediu a melhoria em 22/12/2026 e delegou as escolhas abaixo, feitas por Claude)
- **Data:** 2026-12-22
- **Tipo:** Dados e produto
- **Decisões relacionadas:** ADR 0018, 0035, 0036, 0044, 0051

## Contexto

Cada botão de nota mostrava só o nome curto do nível (Ausente a Excelente). O professor precisava consultar a cartilha fora do sistema, o aluno não sabia o que a nota recebida significava, e não havia como registrar que a redação inteira recebeu zero, e por quê.

## Decisão

1. **Fonte dos textos.** Os seis níveis de cada competência e os motivos de nota zero são cópia literal da [Cartilha do Participante do Enem 2026](https://download.inep.gov.br/publicacoes/institucionais/avaliacoes_e_exames_da_educacao_basica/cartilha_enem_2026.pdf) (Inep). Ficam em `correcao/grade.py`, no código, e não no banco: mudam uma vez por ano e a mudança passa por revisão. Os rótulos curtos dos motivos são do Escriba. Os nomes curtos dos níveis (ADR 0036) não mudam.
2. **Na tela de correção,** cada competência tem um bloco que abre e fecha com os seis níveis, do 200 ao 0, e há outro com os motivos de nota zero. Ficam fechados, para não alongar a tela.
3. **Nota zero.** O professor escolhe um motivo num campo opcional. Com motivo, as cinco competências ficam 0 (regra no serviço e restrição no banco, inclusive sem JavaScript). Sem motivo, continuam livres, e cinco zeros dados à mão seguem valendo.
4. **Motivos.** Os nove da cartilha, inclusive os que dizem respeito à folha de papel, para a lista ser a oficial. O sistema não detecta nenhum deles sozinho.
5. **Aluno.** No resultado, cada competência mostra a descrição do nível recebido. Com nota zero, aparecem o motivo e o texto dele no lugar das descrições. A comparação de versões mostra o motivo.
6. **Notas e painéis.** A redação zerada é uma correção concluída com nota 0 e entra nas médias como qualquer outra.
7. **Auditoria e dados pessoais.** Mudar o motivo junto com as notas cai no evento de nota alterada, sem os valores (ADR 0018). O motivo entra no pacote do atendimento ao titular.

## Alternativas consideradas

- **Só mostrar a lista de motivos, sem registrar.** O aluno receberia 0 sem saber a razão, a não ser que o professor a escrevesse no comentário.
- **Resumir os textos.** Ficariam mais curtos, mas deixariam de ser os critérios oficiais.
- **Textos no banco, editáveis pelo administrador.** Mais telas, e o risco de divergirem da cartilha.

## Consequências

- Quando o Inep publicar a cartilha de um novo ano, os textos precisam ser conferidos um a um.
- Uma mudança só do motivo, com as notas já em zero, não gera evento de auditoria.
- Faltam a conferência visual do Edwu e o teste com o NVDA.
