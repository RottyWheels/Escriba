"""Modelos do módulo atividades. Uso interno: outros módulos usam servicos.py.

Tabelas do ADR 0018: `atividades_texto_motivador`, `atividades_atividade`,
`atividades_atividade_turma` e `atividades_atividade_texto_motivador`. As
referências ao usuário e à turma são por nome ("contas.Turma"): o módulo não
importa os modelos de contas (contrato do import-linter); as perguntas sobre o
perfil passam por `escriba.contas.servicos`.
"""

from datetime import UTC, datetime

from django.conf import settings
from django.db import models
from django.db.models.functions import Length
from django.db.models.lookups import LessThanOrEqual
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from escriba.contas import servicos as contas

TAMANHO_MAXIMO_TEXTO = 20_000
TIPOS_DE_IMAGEM = ["image/png", "image/jpeg", "image/webp"]
# Fora deste intervalo o banco guarda datas que o Python não lê de volta (ADR 0066).
PRIMEIRA_DATA = datetime(2000, 1, 1, tzinfo=UTC)
ULTIMA_DATA = datetime(2100, 1, 1, tzinfo=UTC)


class Categoria(models.TextChoices):
    """Temática do tema da redação: lista fixa (ADR 0071)."""

    CIDADANIA = "cidadania", _("Cidadania e direitos")
    CULTURA = "cultura", _("Cultura")
    EDUCACAO = "educacao", _("Educação")
    INFRAESTRUTURA = "infraestrutura", _("Infraestrutura")
    MEIO_AMBIENTE = "meio-ambiente", _("Meio ambiente")
    SAUDE = "saude", _("Saúde pública")
    SEGURANCA = "seguranca", _("Segurança pública")
    TECNOLOGIA = "tecnologia", _("Tecnologia")
    TRABALHO = "trabalho", _("Trabalho e economia")
    OUTROS = "outros", _("Outros")


# ------------------------------------------------------- texto motivador
class TextoMotivadorQuerySet(models.QuerySet):
    def visiveis_para(self, user) -> "TextoMotivadorQuerySet":
        """Professor: os seus, os das atividades das turmas dele e os das atividades que
        já abriram, de qualquer professor, para ler e copiar o tema (ADR 0071). Aluno: os
        das atividades já iniciadas das turmas em que está aprovado. Administrador: nada."""
        atividades = Atividade.objects.visiveis_para(user)
        if contas.e_professor_aprovado(user):
            return self.filter(
                models.Q(autor=user)
                | models.Q(atividades__in=atividades)
                | models.Q(atividades__inicio_em__lte=timezone.now())
            ).distinct()
        if contas.turmas_aprovadas_ids(user).exists():
            return self.filter(atividades__in=atividades).distinct()
        return self.none()


class TextoMotivador(models.Model):
    """Texto motivador de uma atividade (RF08): texto, imagem ou os dois.

    A linha não é alterada depois de gravada: mudar o conteúdo cria outra (ADR 0071).
    Só atividades do mesmo autor usam a mesma linha; a de outro professor é copiada.

    A imagem fica fora da pasta pública, com nome UUID, e é servida por uma view
    autenticada (ADR 0017). Os metadados dela são colunas daqui, todas preenchidas
    ou todas nulas (ADR 0018). O texto é puro e escapado na exibição.
    """

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("autor"),
        on_delete=models.PROTECT,
        related_name="textos_motivadores",
    )
    titulo = models.CharField(_("título"), max_length=150)
    texto = models.TextField(_("texto"), blank=True)
    # Nulo (e não vazio) quando não há imagem: o CHECK "tudo ou nada" fica simples.
    imagem_nome = models.CharField(  # noqa: DJ001
        _("arquivo da imagem"),
        max_length=100,
        null=True,
        blank=True,
    )
    imagem_tipo = models.CharField(  # noqa: DJ001
        _("tipo da imagem"),
        max_length=20,
        null=True,
        blank=True,
    )
    imagem_tamanho = models.PositiveIntegerField(
        _("tamanho da imagem (bytes)"), null=True, blank=True
    )
    imagem_descricao = models.CharField(  # noqa: DJ001
        _("descrição da imagem"),
        max_length=500,
        null=True,
        blank=True,
    )
    criado_em = models.DateTimeField(_("criado em"), auto_now_add=True)
    atualizado_em = models.DateTimeField(_("atualizado em"), auto_now=True)

    objects = TextoMotivadorQuerySet.as_manager()

    class Meta:
        db_table = "atividades_texto_motivador"
        verbose_name = _("texto motivador")
        verbose_name_plural = _("textos motivadores")
        ordering = ["titulo", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(titulo=""), name="atividades_texto_motivador_titulo"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    imagem_nome__isnull=True,
                    imagem_tipo__isnull=True,
                    imagem_tamanho__isnull=True,
                    imagem_descricao__isnull=True,
                )
                | models.Q(
                    imagem_nome__isnull=False,
                    imagem_tipo__isnull=False,
                    imagem_tipo__in=TIPOS_DE_IMAGEM,
                    imagem_tamanho__isnull=False,
                    imagem_descricao__isnull=False,
                ),
                name="atividades_texto_motivador_imagem_completa",
            ),
            models.CheckConstraint(
                condition=~models.Q(texto="") | models.Q(imagem_nome__isnull=False),
                name="atividades_texto_motivador_texto_ou_imagem",
            ),
            models.CheckConstraint(
                condition=LessThanOrEqual(Length("texto"), TAMANHO_MAXIMO_TEXTO),
                name="atividades_texto_motivador_tamanho",
            ),
        ]

    def __str__(self) -> str:
        return self.titulo

    @property
    def tem_imagem(self) -> bool:
        return self.imagem_nome is not None


# --------------------------------------------------------------- atividade
class AtividadeQuerySet(models.QuerySet):
    def visiveis_para(self, user) -> "AtividadeQuerySet":
        """Professor: as que criou e as das turmas dele (regra decidida 4: o acesso
        segue o professor atual da turma). Aluno: as já iniciadas da turma em que está
        aprovado (RN04 e ADR 0020). Administrador e os demais: nada."""
        if contas.e_professor_aprovado(user):
            return self.filter(models.Q(autor=user) | models.Q(turmas__professor=user)).distinct()
        turmas = contas.turmas_aprovadas_ids(user)
        return self.filter(turmas__in=turmas, inicio_em__lte=timezone.now()).distinct()


class Atividade(models.Model):
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("autor"),
        on_delete=models.PROTECT,
        related_name="atividades_criadas",
    )
    tema = models.CharField(_("tema"), max_length=300)
    # Vazia só nas atividades anteriores ao ADR 0071.
    categoria = models.CharField(
        _("temática"), max_length=20, choices=Categoria.choices, blank=True
    )
    inicio_em = models.DateTimeField(_("início"))
    prazo_em = models.DateTimeField(_("prazo"))
    turmas = models.ManyToManyField(
        "contas.Turma",
        through="AtividadeTurma",
        related_name="atividades",
        verbose_name=_("turmas"),
    )
    textos = models.ManyToManyField(
        TextoMotivador,
        through="AtividadeTextoMotivador",
        related_name="atividades",
        verbose_name=_("textos motivadores"),
    )
    criado_em = models.DateTimeField(_("criado em"), auto_now_add=True)
    atualizado_em = models.DateTimeField(_("atualizado em"), auto_now=True)

    objects = AtividadeQuerySet.as_manager()

    class Meta:
        db_table = "atividades_atividade"
        verbose_name = _("atividade")
        verbose_name_plural = _("atividades")
        ordering = ["-prazo_em", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(inicio_em__lt=models.F("prazo_em")),
                name="atividades_atividade_inicio_antes_do_prazo",
            ),
            models.CheckConstraint(
                condition=models.Q(inicio_em__gte=PRIMEIRA_DATA, prazo_em__lt=ULTIMA_DATA),
                name="atividades_atividade_datas_legiveis",
            ),
            models.CheckConstraint(condition=~models.Q(tema=""), name="atividades_atividade_tema"),
            models.CheckConstraint(
                condition=models.Q(categoria__in=["", *Categoria.values]),
                name="atividades_atividade_categoria",
            ),
        ]

    def __str__(self) -> str:
        return self.tema

    def situacao(self, agora=None, *, prazo=None) -> str:
        """`prazo` é o que vale para quem olha, se o dele foi estendido (ADR 0058)."""
        agora = agora or timezone.now()
        if agora < self.inicio_em:
            return "agendada"
        if agora < (prazo or self.prazo_em):
            return "aberta"
        return "encerrada"

    def textos_em_ordem(self):
        return self.textos.order_by("atividadetextomotivador__ordem")


class AtividadeTurma(models.Model):
    atividade = models.ForeignKey(Atividade, on_delete=models.CASCADE)
    # Só turma sem alunos pode ser apagada (contas); o vínculo some junto.
    turma = models.ForeignKey("contas.Turma", on_delete=models.CASCADE)

    class Meta:
        db_table = "atividades_atividade_turma"
        constraints = [
            models.UniqueConstraint(
                fields=["atividade", "turma"], name="atividades_atividade_turma_unica"
            ),
        ]

    def __str__(self) -> str:
        return f"atividade {self.atividade_id}, turma {self.turma_id}"


class AtividadeTextoMotivador(models.Model):
    atividade = models.ForeignKey(Atividade, on_delete=models.CASCADE)
    # Texto em uso não pode ser apagado do banco do professor.
    texto = models.ForeignKey(TextoMotivador, on_delete=models.PROTECT)
    ordem = models.PositiveSmallIntegerField(_("ordem"))

    class Meta:
        db_table = "atividades_atividade_texto_motivador"
        ordering = ["ordem"]
        constraints = [
            models.UniqueConstraint(
                fields=["atividade", "texto"], name="atividades_atividade_texto_unico"
            ),
            # Adiável, para reordenar os textos numa transação só (ADR 0018).
            models.UniqueConstraint(
                fields=["atividade", "ordem"],
                name="atividades_atividade_texto_ordem",
                deferrable=models.Deferrable.DEFERRED,
            ),
        ]

    def __str__(self) -> str:
        return f"atividade {self.atividade_id}, texto {self.texto_id}, ordem {self.ordem}"


class PrazoIndividual(models.Model):
    """O prazo que o professor estendeu para um aluno numa atividade (ADR 0058). Só
    vale enquanto for depois do prazo da atividade."""

    atividade = models.ForeignKey(
        Atividade,
        verbose_name=_("atividade"),
        on_delete=models.CASCADE,
        related_name="prazos_individuais",
    )
    aluno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("aluno"),
        on_delete=models.CASCADE,
        related_name="prazos_individuais",
    )
    prazo_em = models.DateTimeField(_("prazo"))
    atualizado_em = models.DateTimeField(_("atualizado em"), auto_now=True)

    class Meta:
        db_table = "atividades_prazo_individual"
        verbose_name = _("prazo individual")
        verbose_name_plural = _("prazos individuais")
        constraints = [
            models.UniqueConstraint(
                fields=["atividade", "aluno"], name="atividades_prazo_individual_unico"
            ),
            models.CheckConstraint(
                condition=models.Q(prazo_em__gte=PRIMEIRA_DATA, prazo_em__lt=ULTIMA_DATA),
                name="atividades_prazo_individual_data_legivel",
            ),
        ]

    def __str__(self) -> str:
        return f"atividade {self.atividade_id}, aluno {self.aluno_id}"
