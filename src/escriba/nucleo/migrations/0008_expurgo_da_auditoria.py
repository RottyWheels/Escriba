"""Eventos de retenção e o expurgo da auditoria com mais de 183 dias (ADR 0026)."""

from django.db import migrations, models


# A trilha continua imutável (ADR 0018): UPDATE sempre é recusado. O DELETE só passa
# no expurgo (ADR 0026): com a marca escriba.expurgo_auditoria ligada na transação
# (SET LOCAL, feito por nucleo.servicos.expurgar_auditoria) e só para eventos com mais
# de 183 dias, o prazo mínimo do Marco Civil. Uma exclusão por engano, pelo ORM ou por
# SQL solto, continua barrada; e nem o expurgo apaga um evento recente.
PERMITIR_EXPURGO = """
CREATE OR REPLACE FUNCTION nucleo_evento_auditoria_imutavel() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE'
       AND current_setting('escriba.expurgo_auditoria', true) = 'on'
       AND OLD.criado_em < now() - interval '183 days' THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'nucleo_evento_auditoria é imutável (ADR 0018)'
        USING ERRCODE = 'restrict_violation';
END;
$$;
"""

SEMPRE_IMUTAVEL = """
CREATE OR REPLACE FUNCTION nucleo_evento_auditoria_imutavel() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'nucleo_evento_auditoria é imutável (ADR 0018)'
        USING ERRCODE = 'restrict_violation';
END;
$$;
"""



class Migration(migrations.Migration):

    dependencies = [
        ('nucleo', '0007_tipos_de_denuncia'),
    ]

    operations = [
        migrations.RunSQL(PERMITIR_EXPURGO, SEMPRE_IMUTAVEL),
        migrations.RemoveConstraint(
            model_name='eventoauditoria',
            name='nucleo_evento_auditoria_tipo_valido',
        ),
        migrations.AlterField(
            model_name='eventoauditoria',
            name='tipo',
            field=models.CharField(choices=[('login', 'Login'), ('login_falhou', 'Falha de login'), ('mfa_ativado', 'MFA ativado'), ('mfa_desativado', 'MFA desativado'), ('mfa_codigos_regenerados', 'Códigos de recuperação regenerados'), ('mfa_falhou', 'Falha no MFA'), ('administrador_criado', 'Administrador criado'), ('professor_aprovado', 'Professor aprovado'), ('professor_recusado', 'Professor recusado'), ('aluno_turma_solicitada', 'Entrada na turma solicitada'), ('aluno_turma_aprovada', 'Entrada na turma aprovada'), ('aluno_turma_recusada', 'Entrada na turma recusada'), ('aluno_turma_removida', 'Aluno removido da turma'), ('aluno_turma_alterada', 'Turma do aluno alterada'), ('conta_excluida', 'Conta excluída'), ('atividade_prazo_alterado', 'Prazo da atividade alterado'), ('redacao_acessada', 'Redação aberta pelo professor'), ('redacao_pdf_acessado', 'PDF da redação baixado'), ('nota_alterada', 'Nota da redação alterada'), ('denuncia_registrada', 'Denúncia registrada'), ('denuncia_respondida', 'Denúncia respondida'), ('denuncias_excluidas', 'Denúncias vencidas excluídas'), ('auditoria_expurgada', 'Eventos antigos da auditoria expurgados')], max_length=40, verbose_name='tipo'),
        ),
        migrations.AddConstraint(
            model_name='eventoauditoria',
            constraint=models.CheckConstraint(condition=models.Q(('tipo__in', ['login', 'login_falhou', 'mfa_ativado', 'mfa_desativado', 'mfa_codigos_regenerados', 'mfa_falhou', 'administrador_criado', 'professor_aprovado', 'professor_recusado', 'aluno_turma_solicitada', 'aluno_turma_aprovada', 'aluno_turma_recusada', 'aluno_turma_removida', 'aluno_turma_alterada', 'conta_excluida', 'atividade_prazo_alterado', 'redacao_acessada', 'redacao_pdf_acessado', 'nota_alterada', 'denuncia_registrada', 'denuncia_respondida', 'denuncias_excluidas', 'auditoria_expurgada'])), name='nucleo_evento_auditoria_tipo_valido'),
        ),
    ]
