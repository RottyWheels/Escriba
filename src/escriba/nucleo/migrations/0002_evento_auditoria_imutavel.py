"""Gatilho que torna a trilha de auditoria imutável (ADR 0018).

UPDATE e DELETE são recusados linha a linha. TRUNCATE não é bloqueado, porque os
testes que usam transações reais limpam o banco com ele.
"""

from django.db import migrations

CRIAR = """
CREATE FUNCTION nucleo_evento_auditoria_imutavel() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'nucleo_evento_auditoria é imutável (ADR 0018)'
        USING ERRCODE = 'restrict_violation';
END;
$$;

CREATE TRIGGER nucleo_evento_auditoria_imutavel
    BEFORE UPDATE OR DELETE ON nucleo_evento_auditoria
    FOR EACH ROW EXECUTE FUNCTION nucleo_evento_auditoria_imutavel();
"""

DESFAZER = """
DROP TRIGGER IF EXISTS nucleo_evento_auditoria_imutavel ON nucleo_evento_auditoria;
DROP FUNCTION IF EXISTS nucleo_evento_auditoria_imutavel();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("nucleo", "0001_evento_auditoria"),
    ]

    operations = [
        migrations.RunSQL(CRIAR, DESFAZER),
    ]
