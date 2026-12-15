"""Modelos do módulo nucleo. Uso interno: outros módulos usam servicos.py."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class TipoEvento(models.TextChoices):
    """Eventos da trilha de auditoria (ADR 0007, 0017, 0018 e 0020).

    A lista fica no banco como CHECK com texto (ADR 0018): um evento novo
    entra aqui e ganha uma migração.
    """

    LOGIN = "login", _("Login")
    LOGIN_FALHOU = "login_falhou", _("Falha de login")
    MFA_ATIVADO = "mfa_ativado", _("MFA ativado")
    MFA_DESATIVADO = "mfa_desativado", _("MFA desativado")
    MFA_CODIGOS_REGENERADOS = "mfa_codigos_regenerados", _("Códigos de recuperação regenerados")
    MFA_FALHOU = "mfa_falhou", _("Falha no MFA")
    ADMINISTRADOR_CRIADO = "administrador_criado", _("Administrador criado")
    PROFESSOR_APROVADO = "professor_aprovado", _("Professor aprovado")
    PROFESSOR_RECUSADO = "professor_recusado", _("Professor recusado")
    ALUNO_TURMA_SOLICITADA = "aluno_turma_solicitada", _("Entrada na turma solicitada")
    ALUNO_TURMA_APROVADA = "aluno_turma_aprovada", _("Entrada na turma aprovada")
    ALUNO_TURMA_RECUSADA = "aluno_turma_recusada", _("Entrada na turma recusada")
    ALUNO_TURMA_REMOVIDA = "aluno_turma_removida", _("Aluno removido da turma")
    ALUNO_TURMA_ALTERADA = "aluno_turma_alterada", _("Turma do aluno alterada")
    CONTA_EXCLUIDA = "conta_excluida", _("Conta excluída")
    ATIVIDADE_PRAZO_ALTERADO = "atividade_prazo_alterado", _("Prazo da atividade alterado")
    REDACAO_ACESSADA = "redacao_acessada", _("Redação aberta pelo professor")
    REDACAO_PDF_ACESSADO = "redacao_pdf_acessado", _("PDF da redação baixado")
    NOTA_ALTERADA = "nota_alterada", _("Nota da redação alterada")
    DENUNCIA_REGISTRADA = "denuncia_registrada", _("Denúncia registrada")
    DENUNCIA_RESPONDIDA = "denuncia_respondida", _("Denúncia respondida")
    DENUNCIAS_EXCLUIDAS = "denuncias_excluidas", _("Denúncias vencidas excluídas")
    AUDITORIA_EXPURGADA = "auditoria_expurgada", _("Eventos antigos da auditoria expurgados")
    DADOS_EXPORTADOS = "dados_exportados", _("Dados de uma conta exportados a pedido")
    DADOS_CORRIGIDOS = "dados_corrigidos", _("Nome ou matrícula de uma conta corrigidos a pedido")


class EventoAuditoria(models.Model):
    """Trilha única de auditoria (ADR 0018).

    Imutável por gatilho (migração 0002). O único DELETE aceito é o do expurgo dos
    eventos com mais de 6 meses, pela função `expurgar_auditoria` (migração 0008).
    A referência ao ator e ao alvo é polimórfica e sem FK, para sobreviver à exclusão
    da conta. Guarda só ids: nada de nomes, emails, IP ou valores de nota.
    """

    tipo = models.CharField(_("tipo"), max_length=40, choices=TipoEvento.choices)
    ator_id = models.BigIntegerField(_("id do ator"), null=True, blank=True)
    alvo_tipo = models.CharField(_("tipo do alvo"), max_length=60, blank=True)
    alvo_id = models.BigIntegerField(_("id do alvo"), null=True, blank=True)
    dados = models.JSONField(_("dados (só ids)"), default=dict, blank=True)
    criado_em = models.DateTimeField(_("criado em"), auto_now_add=True)

    class Meta:
        db_table = "nucleo_evento_auditoria"
        verbose_name = _("evento de auditoria")
        verbose_name_plural = _("eventos de auditoria")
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
