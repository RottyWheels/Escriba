# ADR 0037: Decisões dos textos legais

- **Status:** Aceita (aprovada pelo Edwu em 16/12/2026)
- **Data:** 2026-12-16
- **Tipo:** Privacidade
- **Decisões relacionadas:** ADR 0006, 0015, 0020, 0026, 0028, 0031

## Contexto

Termos, privacidade e "Segurança e riscos" estavam em rascunho (ADR 0026 e 0031), com pontos que só o responsável pelo projeto podia decidir. Eles foram listados ao Edwu com uma recomendação para cada um, e o Edwu aprovou as recomendações em 16/12/2026.

## Decisão

1. **Controlador.** As páginas publicam o nome completo: Edwu Morais Braga.
2. **Contato.** O canal de denúncia e contato e, por enquanto, o email pessoal do Edwu. Nenhum encarregado é nomeado.
3. **Logs do servidor com IP.** Guardados por 6 meses.
4. **Cópias de segurança.** Guardadas por até 30 dias. A política de privacidade diz que um dado apagado pode continuar nelas por esse tempo.
5. **Contas paradas.** Não são apagadas automaticamente.
6. **Confirmação de identidade.** O pedido do próprio usuário é confirmado pelo email da conta; o do responsável, com o professor da turma do aluno.
7. **Fornecedores.** A política nomeia a Amazon: Lightsail para o servidor e SES para o envio de emails, os dois em São Paulo.
8. **Status dos textos.** Continuam marcados como rascunho até uma revisão jurídica e dizem que não são parecer jurídico. A `VERSAO_TERMOS` não muda enquanto isso (ADR 0026).

O texto sobre a trilha de auditoria passa a dizer os prazos que o código já aplica (ADR 0028): 1 ano para registros de acesso e 5 anos para os demais eventos.

## Consequências

**Positivas**
- A política diz quem é o controlador, como falar com essa pessoa e por quanto tempo cada dado fica.

**Negativas**
- O email pessoal fica público nas páginas e no repositório. Trocar por um email do projeto exige mudar os templates e o catálogo.
- O deploy passa a ter de cumprir dois prazos: rotação dos logs em 6 meses e descarte dos backups e snapshots em 30 dias.

## Como medir

- No deploy: conferir a rotação dos logs e a retenção dos backups e dos snapshots do Lightsail.
- Na revisão jurídica: conferir bases legais, direitos, prazos e o procedimento de identidade.
