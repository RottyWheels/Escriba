"""Gatilho que congela a redação (ADR 0018, RS02).

- O conteúdo (formato, texto, colunas do PDF, hash e hora do envio) só muda
  enquanto o status é `aguardando`: depois que a correção começa, reenviar nunca
  apaga nem troca o que o professor corrige.
- Aluno, atividade, turma e hora do primeiro envio nunca mudam: a turma é
  gravada no primeiro envio, e o acesso do professor segue essa turma.

DELETE continua livre: a exclusão da conta do aluno apaga as redações (LGPD).
"""

from django.db import migrations

CRIAR = """
CREATE FUNCTION redacoes_redacao_congelada() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF (NEW.aluno_id, NEW.atividade_id, NEW.turma_id, NEW.primeiro_envio_em)
        IS DISTINCT FROM
       (OLD.aluno_id, OLD.atividade_id, OLD.turma_id, OLD.primeiro_envio_em) THEN
        RAISE EXCEPTION 'redacoes_redacao: aluno, atividade, turma e primeiro envio são imutáveis (ADR 0018)'
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF OLD.status <> 'aguardando' AND
       (NEW.formato, NEW.texto, NEW.pdf_nome, NEW.pdf_tamanho, NEW.pdf_paginas,
        NEW.hash_conteudo, NEW.enviado_em)
        IS DISTINCT FROM
       (OLD.formato, OLD.texto, OLD.pdf_nome, OLD.pdf_tamanho, OLD.pdf_paginas,
        OLD.hash_conteudo, OLD.enviado_em) THEN
        RAISE EXCEPTION 'redacoes_redacao: o conteúdo não muda depois que a correção começa (RS02)'
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER redacoes_redacao_congelada
    BEFORE UPDATE ON redacoes_redacao
    FOR EACH ROW EXECUTE FUNCTION redacoes_redacao_congelada();
"""

DESFAZER = """
DROP TRIGGER IF EXISTS redacoes_redacao_congelada ON redacoes_redacao;
DROP FUNCTION IF EXISTS redacoes_redacao_congelada();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("redacoes", "0001_inicial"),
    ]

    operations = [
        migrations.RunSQL(CRIAR, DESFAZER),
    ]
