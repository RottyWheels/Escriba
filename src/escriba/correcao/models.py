"""Modelos do módulo correcao. Uso interno: outros módulos usam servicos.py.

Tabelas do ADR 0018: `correcao_correcao`, `correcao_marcador` e
`correcao_marcador_tipo`. A redação é referida por nome ("redacoes.Redacao"):
o módulo não importa os modelos de redacoes nem de atividades (contratos do
import-linter); o escopo e a permissão vêm de `escriba.redacoes.servicos`.
"""

from django.conf import settings
from django.db import models
from django.db.models import Func, IntegerField
from django.db.models.functions import Length
from django.db.models.lookups import Exact, LessThanOrEqual
from django.utils.translation import gettext_lazy as _

from escriba.contas import servicos as contas
from escriba.redacoes import servicos as redacoes

from .grade import MotivoZero

NOTAS_VALIDAS = [0, 40, 80, 120, 160, 200]
COMPETENCIAS = ["nota_c1", "nota_c2", "nota_c3", "nota_c4", "nota_c5"]
TAMANHO_MAXIMO_COMENTARIO = 5_000
TAMANHO_MAXIMO_COMENTARIO_MARCADOR = 1_000
CAMPOS_TEXTO = ("inicio", "fim")
CAMPOS_PDF = ("pagina", "x", "y", "largura", "altura")


class NumNonNulls(Func):
    """`num_nonnulls(...)` do PostgreSQL: quantos argumentos não são nulos."""

    function = "num_nonnulls"
    output_field = IntegerField()


# ------------------------------------------------------------ tipo de marcador
class MarcadorTipo(models.Model):
    """Tipo de marcador (RF21 a RF24), semeado pela migração 0002.

    Tabela, e não enum, para poder ganhar tipos sem mudar código (ADR 0018). O
    `estilo` é a marca não cromática (RNF12): único, para dois tipos nunca se
    distinguirem só pela cor.
    """

    codigo = models.SlugField(_("código"), max_length=30, unique=True)
    nome = models.CharField(_("nome"), max_length=50, unique=True)
    sigla = models.CharField(_("sigla"), max_length=4, unique=True)
    cor = models.CharField(_("cor"), max_length=7)
    estilo = models.CharField(_("estilo"), max_length=20, unique=True)
    ordem = models.PositiveSmallIntegerField(_("ordem"), unique=True)

    class Meta:
        db_table = "correcao_marcador_tipo"
        verbose_name = _("tipo de marcador")
        verbose_name_plural = _("tipos de marcador")
        ordering = ["ordem"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cor__regex=r"^#[0-9a-f]{6}$"), name="correcao_tipo_cor"
            ),
        ]

    def __str__(self) -> str:
        return self.nome


# -------------------------------------------------------------------- correção
class CorrecaoQuerySet(models.QuerySet):
    def visiveis_para(self, user) -> "CorrecaoQuerySet":
        """Professor: as das redações que ele vê (professor atual da turma). Aluno: só
        as concluídas das próprias redações (RN14 e RF29). Administrador: nada."""
        visiveis = self.filter(redacao__in=redacoes.redacoes_visiveis_para(user))
        if contas.e_aluno(user):
            return visiveis.filter(redacao__status=redacoes.Status.CONCLUIDA)
        return visiveis


class Correcao(models.Model):
    """Uma correção por redação (RN11): notas das cinco competências, comentário geral
    e os marcadores. Rascunho enquanto a redação está "em correção"; o aluno só a vê
    depois de concluída (RN14)."""

    redacao = models.OneToOneField(
        "redacoes.Redacao",
        verbose_name=_("redação"),
        on_delete=models.CASCADE,
        related_name="correcao",
    )
    # Quem corrigiu. O professor que exclui a conta é anonimizado, não apagado.
    professor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("professor"),
        on_delete=models.PROTECT,
        related_name="correcoes",
    )
    nota_c1 = models.PositiveSmallIntegerField(_("competência 1"), null=True, blank=True)
    nota_c2 = models.PositiveSmallIntegerField(_("competência 2"), null=True, blank=True)
    nota_c3 = models.PositiveSmallIntegerField(_("competência 3"), null=True, blank=True)
    nota_c4 = models.PositiveSmallIntegerField(_("competência 4"), null=True, blank=True)
    nota_c5 = models.PositiveSmallIntegerField(_("competência 5"), null=True, blank=True)
    # Nula enquanto falta alguma competência (soma com nulo é nulo no SQL).
    nota_final = models.GeneratedField(
        expression=models.F("nota_c1")
        + models.F("nota_c2")
        + models.F("nota_c3")
        + models.F("nota_c4")
        + models.F("nota_c5"),
        output_field=models.PositiveSmallIntegerField(),
        db_persist=True,
        verbose_name=_("nota final"),
    )
    # Preenchido quando a redação inteira recebe zero; as cinco notas ficam 0 (ADR 0054).
    motivo_zero = models.CharField(
        _("motivo da nota zero"), max_length=30, choices=MotivoZero, blank=True, default=""
    )
    comentario = models.TextField(_("comentário geral"), blank=True)
    concluida_em = models.DateTimeField(_("concluída em"), null=True, blank=True)
    # Preenchido quando o email ao aluno sai, para não repetir ao reabrir (ADR 0052).
    email_enviado_em = models.DateTimeField(
        _("email enviado em"), null=True, blank=True, editable=False
    )
    criado_em = models.DateTimeField(_("criada em"), auto_now_add=True)
    atualizado_em = models.DateTimeField(_("atualizada em"), auto_now=True)

    objects = CorrecaoQuerySet.as_manager()

    class Meta:
        db_table = "correcao_correcao"
        verbose_name = _("correção")
        verbose_name_plural = _("correções")
        constraints = [
            *[
                models.CheckConstraint(
                    condition=models.Q(**{f"{campo}__in": NOTAS_VALIDAS})
                    | models.Q(**{f"{campo}__isnull": True}),
                    name=f"correcao_correcao_{campo}",
                )
                for campo in COMPETENCIAS
            ],
            models.CheckConstraint(
                condition=LessThanOrEqual(Length("comentario"), TAMANHO_MAXIMO_COMENTARIO),
                name="correcao_correcao_comentario",
            ),
            # Concluída só com as cinco notas.
            models.CheckConstraint(
                condition=models.Q(concluida_em__isnull=True)
                | models.Q(
                    nota_c1__isnull=False,
                    nota_c2__isnull=False,
                    nota_c3__isnull=False,
                    nota_c4__isnull=False,
                    nota_c5__isnull=False,
                ),
                name="correcao_correcao_concluida_com_notas",
            ),
            models.CheckConstraint(
                condition=models.Q(motivo_zero__in=["", *MotivoZero.values]),
                name="correcao_correcao_motivo_zero",
            ),
            models.CheckConstraint(
                condition=models.Q(motivo_zero="")
                | models.Q(nota_c1=0, nota_c2=0, nota_c3=0, nota_c4=0, nota_c5=0),
                name="correcao_correcao_motivo_zero_sem_pontos",
            ),
        ]

    def __str__(self) -> str:
        return f"correção da redação {self.redacao_id}"

    def notas(self) -> list[int | None]:
        return [getattr(self, campo) for campo in COMPETENCIAS]


# -------------------------------------------------------------------- marcador
class Marcador(models.Model):
    """Um trecho ou área marcada (RS06): registro próprio, nunca cópia do HTML.

    Texto: `[inicio, fim)` em code points sobre o texto da redação em NFC. PDF:
    página a partir de 1 e retângulo normalizado entre 0 e 1 (origem no canto
    superior esquerdo). A geometria é exclusiva e completa (ADR 0018). A repetição
    (RF23) é um marcador por ocorrência, ligados pelo mesmo `grupo`.
    """

    correcao = models.ForeignKey(
        Correcao, verbose_name=_("correção"), on_delete=models.CASCADE, related_name="marcadores"
    )
    tipo = models.ForeignKey(
        MarcadorTipo, verbose_name=_("tipo"), on_delete=models.PROTECT, related_name="marcadores"
    )
    comentario = models.TextField(_("comentário"), blank=True)
    inicio = models.PositiveIntegerField(_("início"), null=True, blank=True)
    fim = models.PositiveIntegerField(_("fim"), null=True, blank=True)
    pagina = models.PositiveSmallIntegerField(_("página"), null=True, blank=True)
    x = models.FloatField(_("x"), null=True, blank=True)
    y = models.FloatField(_("y"), null=True, blank=True)
    largura = models.FloatField(_("largura"), null=True, blank=True)
    altura = models.FloatField(_("altura"), null=True, blank=True)
    grupo = models.UUIDField(_("grupo"), null=True, blank=True)
    criado_em = models.DateTimeField(_("criado em"), auto_now_add=True)

    class Meta:
        db_table = "correcao_marcador"
        verbose_name = _("marcador")
        verbose_name_plural = _("marcadores")
        ordering = ["pagina", "inicio", "y", "x", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    Exact(NumNonNulls(*CAMPOS_TEXTO), 2), Exact(NumNonNulls(*CAMPOS_PDF), 0)
                )
                | models.Q(
                    Exact(NumNonNulls(*CAMPOS_TEXTO), 0), Exact(NumNonNulls(*CAMPOS_PDF), 5)
                ),
                name="correcao_marcador_geometria",
            ),
            models.CheckConstraint(
                condition=models.Q(inicio__isnull=True) | models.Q(fim__gt=models.F("inicio")),
                name="correcao_marcador_trecho",
            ),
            models.CheckConstraint(
                condition=models.Q(pagina__isnull=True)
                | models.Q(
                    pagina__gte=1,
                    x__gte=0,
                    y__gte=0,
                    largura__gt=0,
                    altura__gt=0,
                    x__lte=1 - models.F("largura"),
                    y__lte=1 - models.F("altura"),
                ),
                name="correcao_marcador_area",
            ),
            models.CheckConstraint(
                condition=LessThanOrEqual(Length("comentario"), TAMANHO_MAXIMO_COMENTARIO_MARCADOR),
                name="correcao_marcador_comentario",
            ),
        ]

    def __str__(self) -> str:
        return f"marcador {self.pk} ({self.tipo_id}) da correção {self.correcao_id}"

    @property
    def no_texto(self) -> bool:
        return self.inicio is not None
