"""Modelos do módulo redacoes. Uso interno: outros módulos usam servicos.py.

Tabela `redacoes_redacao` do ADR 0018. As referências ao aluno, à atividade e
à turma são por nome: o módulo não importa os modelos de contas nem de
atividades (contrato do import-linter); as perguntas sobre o perfil passam por
`escriba.contas.servicos`.
"""

from django.conf import settings
from django.db import models
from django.db.models.functions import Length
from django.db.models.lookups import LessThanOrEqual
from django.utils.translation import gettext_lazy as _

from escriba.contas import servicos as contas

TAMANHO_MAXIMO_TEXTO = 20_000


class Formato(models.TextChoices):
    TEXTO = "texto", _("Texto")
    PDF = "pdf", _("PDF")


class Status(models.TextChoices):
    AGUARDANDO = "aguardando", _("Aguardando correção")
    EM_CORRECAO = "em_correcao", _("Em correção")
    CONCLUIDA = "concluida", _("Corrigida")


class RedacaoQuerySet(models.QuerySet):
    def visiveis_para(self, user) -> "RedacaoQuerySet":
        """Aluno: as próprias, de qualquer turma. Professor aprovado: as das turmas de
        que é o professor atual, pela turma gravada no primeiro envio (regra decidida
        4 do ADR 0018). Administrador e os demais: nada (ADR 0017, RNF14)."""
        if contas.e_aluno(user):
            return self.filter(aluno=user)
        if contas.e_professor_aprovado(user):
            return self.filter(turma__professor=user)
        return self.none()


class Redacao(models.Model):
    """Uma versão da redação do aluno numa atividade: texto OU PDF (RF15, RF16 e RF31).

    A versão 1 é o envio dentro do prazo; as seguintes são reescritas, depois de a
    anterior ser corrigida (ADR 0051). Dentro de uma versão não há histórico: o envio
    novo substitui o anterior (ADR 0018). O PDF fica
    fora da pasta pública, com nome UUID, já sanitizado (ADR 0017). Depois que a
    correção começa, o gatilho da migração 0002 recusa mudar o conteúdo (RS02).
    """

    # PROTECT: a conta do aluno só sai pelo gancho de exclusão, que apaga também os
    # PDFs. Um delete por fora falha em vez de deixar arquivo órfão.
    aluno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("aluno"),
        on_delete=models.PROTECT,
        related_name="redacoes",
    )
    atividade = models.ForeignKey(
        "atividades.Atividade",
        verbose_name=_("atividade"),
        on_delete=models.PROTECT,
        related_name="redacoes",
    )
    # Gravada no primeiro envio e imutável: o acesso do professor não muda quando o
    # aluno troca de turma (ADR 0018).
    turma = models.ForeignKey(
        "contas.Turma",
        verbose_name=_("turma"),
        on_delete=models.PROTECT,
        related_name="redacoes",
    )
    versao = models.PositiveSmallIntegerField(_("versão"), default=1)
    formato = models.CharField(_("formato"), max_length=10, choices=Formato.choices)
    # Nulo (e não vazio) no envio em PDF: o CHECK de exclusividade fica simples.
    texto = models.TextField(_("texto"), null=True, blank=True)  # noqa: DJ001
    pdf_nome = models.CharField(  # noqa: DJ001
        _("arquivo do PDF"),
        max_length=100,
        null=True,
        blank=True,
    )
    pdf_tamanho = models.PositiveIntegerField(_("tamanho do PDF (bytes)"), null=True, blank=True)
    pdf_paginas = models.PositiveSmallIntegerField(_("páginas do PDF"), null=True, blank=True)
    hash_conteudo = models.CharField(_("hash SHA-256 do conteúdo"), max_length=64)
    status = models.CharField(
        _("status"), max_length=20, choices=Status.choices, default=Status.AGUARDANDO
    )
    primeiro_envio_em = models.DateTimeField(_("primeiro envio em"))
    enviado_em = models.DateTimeField(_("enviado em"))
    # Quando entrou no resumo diário do professor (ADR 0057); nulo se ainda não entrou.
    resumo_em = models.DateTimeField(_("no resumo diário em"), null=True, blank=True)

    objects = RedacaoQuerySet.as_manager()

    class Meta:
        db_table = "redacoes_redacao"
        verbose_name = _("redação")
        verbose_name_plural = _("redações")
        ordering = ["-enviado_em", "id"]
        constraints = [
            # RN06: uma redação por aluno por atividade, em cada versão (ADR 0051).
            models.UniqueConstraint(
                fields=["aluno", "atividade", "versao"], name="redacoes_redacao_aluno_atividade"
            ),
            models.CheckConstraint(
                condition=models.Q(versao__gte=1), name="redacoes_redacao_versao"
            ),
            models.CheckConstraint(
                condition=models.Q(formato__in=Formato.values), name="redacoes_redacao_formato"
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=Status.values), name="redacoes_redacao_status"
            ),
            models.CheckConstraint(
                condition=LessThanOrEqual(Length("texto"), TAMANHO_MAXIMO_TEXTO),
                name="redacoes_redacao_tamanho",
            ),
            # Exclusividade: texto OU PDF, com as colunas do formato completas.
            models.CheckConstraint(
                condition=models.Q(
                    formato=Formato.TEXTO,
                    texto__isnull=False,
                    pdf_nome__isnull=True,
                    pdf_tamanho__isnull=True,
                    pdf_paginas__isnull=True,
                )
                & ~models.Q(texto="")
                | models.Q(
                    formato=Formato.PDF,
                    texto__isnull=True,
                    pdf_nome__isnull=False,
                    pdf_tamanho__isnull=False,
                    pdf_paginas__isnull=False,
                    pdf_paginas__gte=1,
                ),
                name="redacoes_redacao_texto_ou_pdf",
            ),
            models.CheckConstraint(
                condition=models.Q(hash_conteudo__regex=r"^[0-9a-f]{64}$"),
                name="redacoes_redacao_hash",
            ),
            models.CheckConstraint(
                condition=models.Q(primeiro_envio_em__lte=models.F("enviado_em")),
                name="redacoes_redacao_primeiro_envio",
            ),
        ]

    def __str__(self) -> str:
        return f"redação {self.pk} (aluno {self.aluno_id}, atividade {self.atividade_id})"

    @property
    def reescrita(self) -> bool:
        return self.versao > 1

    @property
    def aguardando(self) -> bool:
        return self.status == Status.AGUARDANDO


class Rascunho(models.Model):
    """O texto que o aluno está escrevendo e ainda não enviou (ADR 0050). Só ele lê;
    some quando a redação é enviada."""

    aluno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("aluno"),
        on_delete=models.CASCADE,
        related_name="rascunhos",
    )
    atividade = models.ForeignKey(
        "atividades.Atividade",
        verbose_name=_("atividade"),
        on_delete=models.CASCADE,
        related_name="rascunhos",
    )
    texto = models.TextField(_("texto"))
    salvo_em = models.DateTimeField(_("salvo em"))

    class Meta:
        db_table = "redacoes_rascunho"
        verbose_name = _("rascunho")
        verbose_name_plural = _("rascunhos")
        constraints = [
            models.UniqueConstraint(
                fields=["aluno", "atividade"], name="redacoes_rascunho_aluno_atividade"
            ),
            models.CheckConstraint(
                condition=LessThanOrEqual(Length("texto"), TAMANHO_MAXIMO_TEXTO),
                name="redacoes_rascunho_tamanho",
            ),
        ]

    def __str__(self) -> str:
        return f"rascunho {self.pk} (aluno {self.aluno_id}, atividade {self.atividade_id})"
