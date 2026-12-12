# ADR 0015: Hospedagem no Amazon Lightsail em São Paulo

- **Status:** Aceita
- **Data:** 2026-12-12
- **Tipo:** Infraestrutura
- **Decisões relacionadas:** ADR 0006, 0009, 0010, 0012, 0014

## Contexto

O RedaWrite é um monólito modular em Django (ADR 0011 e 0012) com PostgreSQL 18 (ADR 0014) e PDFs de até 10 MB guardados fora da pasta pública (RNF14). É um projeto pessoal, então o custo pesa bastante (ADR 0010). O sistema guarda dados de estudantes, alguns menores de idade (RNF13, ADR 0006): hospedar fora do Brasil seria transferência internacional de dados, que exige um mecanismo do artigo 33 da LGPD, como as cláusulas-padrão da Resolução CD/ANPD nº 19/2024. O sistema não pode dormir perto dos prazos e precisa de backup (ADR 0009).

Além disso, o autor quer usar o projeto para aprender AWS.

Opções comparadas em 12/12/2026:

| Opção | Custo mensal | Dados no Brasil | Observação |
| --- | --- | --- | --- |
| Amazon Lightsail, São Paulo | US$ 12 (2 GB RAM, 2 vCPUs, 60 GB SSD, IPv4) | Sim | VPS simples dentro da AWS |
| AWS EC2 + RDS + S3, São Paulo | Acima de US$ 35 (RDS db.t4g.micro: US$ 25) | Sim | Mais robusto, caro para o projeto |
| Hostinger VPS KVM 1 | R$ 29,99 (contrato de 24 meses; renova a R$ 59,99) | Sim | Mais barata |
| Oracle Cloud Always Free, São Paulo | R$ 0 | Sim | Falta de capacidade e recolhimento de máquina ociosa |
| Fly.io, São Paulo | Cerca de US$ 12 | Sim | PaaS gerenciado, preço em dólar com multiplicador regional |
| Railway, Render | US$ 5 a US$ 13 | Não confirmado | Planos gratuitos dormem ou expiram |
| Neon, Supabase (só banco) | R$ 0 | Não | Não hospedam o Django |

## Decisão

O RedaWrite será hospedado no **Amazon Lightsail, na região de São Paulo**, numa instância Linux de US$ 12 por mês (2 GB de RAM, 2 vCPUs, 60 GB de SSD).

- Django, PostgreSQL 18 e um servidor web com HTTPS rodam na mesma instância, com Docker Compose.
- Os PDFs ficam num volume fora da pasta pública, entregues só pela aplicação depois da autorização (ADR 0001).
- Snapshots automáticos da instância e backup diário do banco, com restauração testada (ADR 0009).

**Início com o plano gratuito da AWS.** Contas novas podem escolher o plano gratuito: US$ 100 em créditos no cadastro e até mais US$ 100 ao completar atividades, por até seis meses ou até os créditos acabarem, o que vier primeiro. Nesse período não há cobrança. Quando o plano termina, a AWS suspende a conta e o acesso aos recursos; os dados ficam guardados por 90 dias e voltam ao migrar para o plano pago. Sem a migração em 90 dias, a conta e todo o conteúdo são apagados.

Por isso:

- O plano gratuito é usado só com dados de teste.
- A conta migra para o plano pago **antes** de o plano gratuito acabar e antes de receber dados de alunos reais.
- Um alerta no AWS Budgets avisa quando o gasto passar do previsto.
- Antes de criar a instância, conferir se o Lightsail aparece na lista de serviços liberados no plano gratuito.

**Trilha de evolução dentro da AWS**, um serviço por vez, para aprendizado:

1. **S3** com acesso privado e links temporários para os PDFs e os backups.
2. Banco gerenciado do Lightsail ou **RDS** para PostgreSQL, quando backups e atualizações automáticas valerem o custo.
3. **CloudWatch** com alertas de disponibilidade, sobretudo perto dos prazos.
4. **IAM** com permissões mínimas para a aplicação.

## Consequências

**Positivas**

- Dados no Brasil, sem transferência internacional a justificar (ADR 0006).
- Custo baixo e sem contrato longo; os primeiros meses podem sair de graça.
- Aprendizado de AWS com um caminho claro para serviços maiores.
- A instância não dorme, o que protege os envios perto dos prazos (ADR 0009).

**Negativas**

- Sistema operacional, atualizações de segurança, HTTPS, firewall e backups ficam por conta do autor.
- Cobrança em dólar, sujeita ao câmbio.
- Mais cara que a Hostinger (US$ 12 contra R$ 29,99 por mês).
- Se a migração para o plano pago for esquecida, a conta é suspensa e apagada em 90 dias.
- Tudo numa só instância: uma falha derruba o sistema inteiro até a restauração.

## Como medir (fitness functions)

- Backup diário do banco e dos PDFs guardado fora da instância, com restauração testada.
- Alerta do AWS Budgets configurado e testado.
- Sistema no ar nas 24 horas antes de cada prazo (ADR 0009).
- Atualizações de segurança do sistema operacional aplicadas pelo menos uma vez por mês.

## Referências

- Documento de opções de hospedagem: https://claude.ai/artifact/2VQxkSe4d6oFvPL3te4FDW
- AWS Free Tier, créditos e plano gratuito de 6 meses: https://aws.amazon.com/about-aws/whats-new/2025/07/aws-free-tier-credits-month-free-plan
- AWS Free Tier, documentação: https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier.html
- AWS Free Tier FAQs: https://aws.amazon.com/free/free-tier-faqs/
