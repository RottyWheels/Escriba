"""Modelos do módulo denuncias. Uso interno: outros módulos usam servicos.py."""

import math
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Length
from django.db.models.lookups import LessThanOrEqual
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

TAMANHO_MAXIMO_TEXTO = 5000
TAMANHO_MAXIMO_RESPOSTA = 5000
TAMANHO_PROTOCOLO = 10
# Prazos do ADR 0026: resposta em até 15 dias (LGPD, art. 19), com destaque na fila a
# partir do 10º dia; a denúncia respondida fica guardada por 5 anos.
PRAZO_DE_RESPOSTA = timedelta(days=15)
AVISO_ANTES_DO_PRAZO = timedelta(days=5)
ANOS_DE_GUARDA = 5
# Sem letras e algarismos que se confundem (0/O, 1/I/L), para ditar por telefone.
ALFABETO_PROTOCOLO = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def gerar_protocolo() -> str:
    return "".join(secrets.choice(ALFABETO_PROTOCOLO) for _vez in range(TAMANHO_PROTOCOLO))


class Tipo(models.TextChoices):
    VIOLACAO = "violacao", _("Violação de direitos ou conteúdo abusivo")
    ACESSO_AOS_DADOS = "acesso_aos_dados", _("Pedido de acesso aos dados")
    EXCLUSAO_DA_CONTA = "exclusao_da_conta", _("Pedido de exclusão da conta")
    OUTRO = "outro", _("Outro assunto")


class Status(models.TextChoices):
    ABERTA = "aberta", _("Aberta")
    EM_ANALISE = "em_analise", _("Em análise")
    RESPONDIDA = "respondida", _("Respondida")


class DenunciaQuerySet(models.QuerySet):
    def visiveis_para(self, user) -> "DenunciaQuerySet":
        """Administrador: todas. Quem tem conta: as que enviou. Anônimo: nenhuma."""
        if not user.is_authenticated or not user.is_active:
            return self.none()
        if user.perfil == "administrador":
            return self
        return self.filter(autor=user)


class Denuncia(models.Model):
    """Denúncia ou pedido pelo canal de contato (ADR 0018 e 0020).

    Identifica quem envia (ECA Digital, art. 29, §2): a conta, ou nome e email de quem
    não tem conta. O conteúdo denunciado é uma referência polimórfica opcional, sem FK,
    com uma cópia do texto denunciado no momento da denúncia.
    """

    protocolo = models.CharField(
        _("protocolo"), max_length=TAMANHO_PROTOCOLO, unique=True, default=gerar_protocolo
    )
    tipo = models.CharField(_("tipo"), max_length=20, choices=Tipo.choices)
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("autor"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="denuncias",
    )
    nome = models.CharField(_("nome de quem não tem conta"), max_length=150, blank=True)
    email = models.EmailField(_("email de quem não tem conta"), blank=True)
    alvo_tipo = models.CharField(_("tipo do conteúdo denunciado"), max_length=60, blank=True)
    alvo_id = models.BigIntegerField(_("id do conteúdo denunciado"), null=True, blank=True)
    conteudo = models.TextField(_("cópia do conteúdo denunciado"), blank=True)
    texto = models.TextField(_("relato"))
    status = models.CharField(
        _("status"), max_length=20, choices=Status.choices, default=Status.ABERTA
    )
    resposta = models.TextField(_("resposta"), blank=True)
    respondida_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("respondida por"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    respondida_em = models.DateTimeField(_("respondida em"), null=True, blank=True)
    criado_em = models.DateTimeField(_("criada em"), auto_now_add=True)
    atualizado_em = models.DateTimeField(_("atualizada em"), auto_now=True)

    objects = DenunciaQuerySet.as_manager()

    class Meta:
        db_table = "nucleo_denuncia"
        verbose_name = _("denúncia")
        verbose_name_plural = _("denúncias")
        ordering = ["-criado_em", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(tipo__in=Tipo.values), name="nucleo_denuncia_tipo_valido"
            ),
            models.CheckConstraint(
                condition=Q(status__in=Status.values), name="nucleo_denuncia_status_valido"
            ),
            # Com conta, o contato vem da conta: nome e email ficam vazios. Sem conta, o
            # serviço exige os dois; a conta excluída depois deixa a denúncia sem autor.
            models.CheckConstraint(
                condition=Q(autor__isnull=True) | (Q(nome="") & Q(email="")),
                name="nucleo_denuncia_identifica_quem_envia",
            ),
            models.CheckConstraint(
                condition=Q(alvo_id__isnull=True, alvo_tipo="")
                | Q(alvo_id__isnull=False) & ~Q(alvo_tipo=""),
                name="nucleo_denuncia_alvo_completo",
            ),
            # Respondida só com resposta e data; as outras, sem.
            models.CheckConstraint(
                condition=(Q(status=Status.RESPONDIDA) & ~Q(resposta="") & ~Q(respondida_em=None))
                | (~Q(status=Status.RESPONDIDA) & Q(respondida_em=None)),
                name="nucleo_denuncia_resposta_completa",
            ),
            models.CheckConstraint(
                condition=Q(~Q(texto=""), LessThanOrEqual(Length("texto"), TAMANHO_MAXIMO_TEXTO)),
                name="nucleo_denuncia_texto_tamanho",
            ),
            models.CheckConstraint(
                condition=LessThanOrEqual(Length("resposta"), TAMANHO_MAXIMO_RESPOSTA),
                name="nucleo_denuncia_resposta_tamanho",
            ),
        ]
        indexes = [models.Index(fields=["status", "criado_em"], name="nucleo_denuncia_status_idx")]

    def __str__(self) -> str:
        return f"denúncia {self.protocolo}"

    @property
    def email_de_contato(self) -> str:
        return self.autor.email if self.autor_id else self.email

    @property
    def prazo_em(self):
        """Até quando a denúncia deve ser respondida (15 dias depois do envio)."""
        return self.criado_em + PRAZO_DE_RESPOSTA

    @property
    def situacao_do_prazo(self) -> tuple[str, int] | None:
        """("vencido", dias de atraso) ou ("perto", dias que faltam), para a fila do
        administrador; None se já respondida ou longe do prazo."""
        if self.status == Status.RESPONDIDA:
            return None
        falta = self.prazo_em - timezone.now()
        if falta <= timedelta(0):
            return ("vencido", max(1, math.floor(-falta / timedelta(days=1))))
        if falta <= AVISO_ANTES_DO_PRAZO:
            return ("perto", math.ceil(falta / timedelta(days=1)))
        return None
