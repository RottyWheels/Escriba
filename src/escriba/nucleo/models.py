"""Modelos do módulo nucleo. Uso interno: outros módulos usam servicos.py."""

from django.db import models


class TipoEvento(models.TextChoices):
    """Eventos da trilha de auditoria (ADR 0007, 0017, 0018 e 0020).

    A lista fica no banco como CHECK com texto (ADR 0018): um evento novo
    entra aqui e ganha uma migração.
    """

    LOGIN = "login", "Login"
    LOGIN_FALHOU = "login_falhou", "Falha de login"
    MFA_ATIVADO = "mfa_ativado", "MFA ativado"
    MFA_DESATIVADO = "mfa_desativado", "MFA desativado"
    MFA_CODIGOS_REGENERADOS = "mfa_codigos_regenerados", "Códigos de recuperação regenerados"
    MFA_FALHOU = "mfa_falhou", "Falha no MFA"
    ADMINISTRADOR_CRIADO = "administrador_criado", "Administrador criado"
    PROFESSOR_APROVADO = "professor_aprovado", "Professor aprovado"
    PROFESSOR_RECUSADO = "professor_recusado", "Professor recusado"
    ALUNO_TURMA_SOLICITADA = "aluno_turma_solicitada", "Entrada na turma solicitada"
    ALUNO_TURMA_APROVADA = "aluno_turma_aprovada", "Entrada na turma aprovada"
    ALUNO_TURMA_RECUSADA = "aluno_turma_recusada", "Entrada na turma recusada"
    ALUNO_TURMA_REMOVIDA = "aluno_turma_removida", "Aluno removido da turma"
    ALUNO_TURMA_ALTERADA = "aluno_turma_alterada", "Turma do aluno alterada"
    CONTA_EXCLUIDA = "conta_excluida", "Conta excluída"
    ATIVIDADE_PRAZO_ALTERADO = "atividade_prazo_alterado", "Prazo da atividade alterado"
    REDACAO_ACESSADA = "redacao_acessada", "Redação aberta pelo professor"
    REDACAO_PDF_ACESSADO = "redacao_pdf_acessado", "PDF da redação baixado"
    NOTA_ALTERADA = "nota_alterada", "Nota da redação alterada"


class EventoAuditoria(models.Model):
    """Trilha única de auditoria (ADR 0018).

    Imutável por gatilho (migração 0002). A referência ao ator e ao alvo é
    polimórfica e sem FK, para sobreviver à exclusão da conta. Guarda só ids:
    nada de nomes, emails, IP ou valores de nota.
    """

    tipo = models.CharField("tipo", max_length=40, choices=TipoEvento.choices)
    ator_id = models.BigIntegerField("id do ator", null=True, blank=True)
    alvo_tipo = models.CharField("tipo do alvo", max_length=60, blank=True)
    alvo_id = models.BigIntegerField("id do alvo", null=True, blank=True)
    dados = models.JSONField("dados (só ids)", default=dict, blank=True)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        db_table = "nucleo_evento_auditoria"
        verbose_name = "evento de auditoria"
        verbose_name_plural = "eventos de auditoria"
        ordering = ["-criado_em", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tipo__in=TipoEvento.values),
                name="nucleo_evento_auditoria_tipo_valido",
            ),
            models.CheckConstraint(
                condition=models.Q(alvo_id__isnull=True) | ~models.Q(alvo_tipo=""),
                name="nucleo_evento_auditoria_alvo_com_tipo",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tipo} #{self.pk}"
