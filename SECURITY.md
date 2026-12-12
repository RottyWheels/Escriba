# Política de segurança

O RedaWrite guarda redações e dados de alunos, muitos deles adolescentes. Relatos
de vulnerabilidade são muito bem-vindos.

## Como relatar

**Não abra uma issue pública.** Use o relato privado do GitHub:

1. Vá até a aba **Security** do repositório.
2. Clique em **Report a vulnerability**.
3. Descreva o problema, como reproduzir e o impacto que você imagina.

Só o mantenedor vê o relato. Você recebe uma resposta assim que possível; este é um
projeto pessoal, mantido por uma pessoa, então o prazo é de melhor esforço.

## O que está no escopo

- O código deste repositório.
- A instância em produção, quando existir, sem testes que degradem o serviço
  (sem negação de serviço, sem engenharia social e sem acessar dados de outras pessoas
  além do mínimo para demonstrar o problema).

## Versões com suporte

Só a branch `main` recebe correções de segurança.

## Segredos

Nenhum segredo deve estar no repositório. Se você encontrar uma chave, senha ou token
aqui ou no histórico do Git, relate pelo canal acima para que seja revogado.
