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
    MFA_ATIVADO = "mfa_ativado", _("Verificação em duas etapas ativada")
    MFA_DESATIVADO = "mfa_desativado", _("Verificação em duas etapas desativada")
    MFA_CODIGOS_REGENERADOS = "mfa_codigos_regenerados", _("Códigos de recuperação regenerados")
    MFA_FALHOU = "mfa_falhou", _("Falha na verificação em duas etapas")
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
    CAMPUS_CRIADO = "campus_criado", _("Campus criado")
    CAMPUS_RENOMEADO = "campus_renomeado", _("Campus renomeado")
    CAMPUS_EXCLUIDO = "campus_excluido", _("Campus excluído")
    AUDITORIA_CONSULTADA = "auditoria_consultada", _("Trilha de auditoria consultada")
    CONTA_CONSULTADA = "conta_consultada", _("Cadastro de conta consultado")
    EMAIL_VERIFICADO = "email_verificado", _("Email marcado como verificado")
    NOTAS_EXPORTADAS = "notas_exportadas", _("Notas exportadas em planilha")
    PRAZO_INDIVIDUAL_ALTERADO = "prazo_individual_alterado", _("Prazo de um aluno estendido")
    PRAZO_INDIVIDUAL_REMOVIDO = "prazo_individual_removido", _("Prazo de um aluno restaurado")
    CASO_DE_ABUSO_ABERTO = "caso_de_abuso_aberto", _("Caso de abuso do canal aberto")
    RECURSO_ACEITO = "recurso_aceito", _("Recurso aceito e sanção anulada")
    RECURSO_NEGADO = "recurso_negado", _("Recurso negado e sanção mantida")
    CASOS_DE_ABUSO_EXCLUIDOS = "casos_de_abuso_excluidos", _("Casos de abuso vencidos excluídos")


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


class TipoAviso(models.TextChoices):
    """Avisos mostrados no sininho do site (ADR 0047).

    Como a auditoria, a lista fica no banco como CHECK com texto: um aviso novo
    entra aqui e ganha uma migração.
    """

    CORRECAO_CONCLUIDA = "correcao_concluida", _("Correção concluída")
    CORRECAO_REABERTA = "correcao_reaberta", _("Correção reaberta")
    ENTRADA_APROVADA = "entrada_aprovada", _("Entrada na turma aprovada")
    ENTRADA_RECUSADA = "entrada_recusada", _("Entrada na turma recusada")
    ENTRADA_PEDIDA = "entrada_pedida", _("Pedido de entrada na turma")
    REDACAO_ENVIADA = "redacao_enviada", _("Redação nova")
    PRAZO_ENCERRADO = "prazo_encerrado", _("Prazo da atividade encerrado")
    PRAZO_INDIVIDUAL = "prazo_individual", _("Prazo individual")
    PROFESSOR_PENDENTE = "professor_pendente", _("Professor aguardando aprovação")
    CASO_DE_ABUSO = "caso_de_abuso", _("Uso do canal de denúncia")


class Aviso(models.Model):
    """Um aviso para uma pessoa (ADR 0047).

    Referência ao usuário sem FK, como na auditoria: nucleo não conhece o modelo de
    contas. A exclusão da conta apaga os avisos por gancho. O texto pode citar nomes,
    por isso a guarda é curta: lidos saem em 30 dias, os demais em 90.
    """

    usuario_id = models.BigIntegerField(_("id do usuário"))
    tipo = models.CharField(_("tipo"), max_length=30, choices=TipoAviso.choices)
    texto = models.CharField(_("texto"), max_length=200)
    url = models.CharField(_("endereço"), max_length=200, blank=True)
    # Evita avisar duas vezes do mesmo fato (o prazo encerrado, por exemplo).
    chave = models.CharField(_("chave"), max_length=100, blank=True)
    criado_em = models.DateTimeField(_("criado em"), auto_now_add=True)
    lido_em = models.DateTimeField(_("lido em"), null=True, blank=True)

    class Meta:
        db_table = "nucleo_aviso"
        verbose_name = _("aviso")
        verbose_name_plural = _("avisos")
        ordering = ["-criado_em", "-id"]
        indexes = [models.Index(fields=["usuario_id", "-criado_em"], name="nucleo_aviso_usuario")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tipo__in=TipoAviso.values), name="nucleo_aviso_tipo_valido"
            ),
            models.UniqueConstraint(
                fields=["usuario_id", "chave"],
                condition=~models.Q(chave=""),
                name="nucleo_aviso_chave_unica",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tipo} #{self.pk}"


class Expurgo(models.TextChoices):
    """Os comandos de exclusão por prazo, agendados no servidor."""

    AUDITORIA = "auditoria", _("Auditoria")
    DENUNCIAS = "denuncias", _("Denúncias")
    AVISOS = "avisos", _("Avisos")
    RASCUNHOS = "rascunhos", _("Rascunhos")
    CONTAS = "contas", _("Contas não confirmadas")


class ExecucaoDeExpurgo(models.Model):
    """Quando cada expurgo rodou pela última vez, mesmo sem apagar nada (ADR 0048).

    Fica fora da auditoria: é estado de operação, uma linha por expurgo, regravada a
    cada execução.
    """

    expurgo = models.CharField(_("expurgo"), max_length=20, choices=Expurgo.choices, unique=True)
    executado_em = models.DateTimeField(_("executado em"))

    class Meta:
        db_table = "nucleo_execucao_de_expurgo"
        verbose_name = _("execução de expurgo")
        verbose_name_plural = _("execuções de expurgo")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(expurgo__in=Expurgo.values),
                name="nucleo_execucao_de_expurgo_valido",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.expurgo} em {self.executado_em:%d/%m/%Y %H:%M}"
