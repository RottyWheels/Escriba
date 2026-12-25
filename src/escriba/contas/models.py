"""Modelos do módulo contas. Uso interno: outros módulos usam servicos.py.

Tabelas `contas_campus`, `contas_turma` e `contas_usuario` (ADR 0018). Cada
modelo tem um QuerySet com `visiveis_para(user)`, a primeira das três camadas
de autorização (ADR 0017): esquecer o filtro devolve nada, não tudo.
"""

import secrets
import unicodedata

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _


class Perfil(models.TextChoices):
    ALUNO = "aluno", _("Aluno")
    PROFESSOR = "professor", _("Professor")
    ADMINISTRADOR = "administrador", _("Administrador")


def normalizar_matricula(matricula: str | None) -> str | None:
    """Tira os espaços e põe em maiúsculas; vazio vira nulo (ADR 0018)."""
    if matricula is None:
        return None
    normalizada = "".join(matricula.split()).upper()
    return normalizada or None


_COMECOS_DE_FORMULA = tuple("=+-@\uff1d\uff0b\uff0d\uff20")


def nome_invalido(nome: str) -> bool:
    """Caracteres de controle ou que não cabem em XML, e começo de fórmula de planilha
    (ADR 0069)."""
    proibidos = any(unicodedata.category(c) == "Cc" or c in "\ufffe\uffff" for c in nome)
    return proibidos or nome.lstrip().startswith(_COMECOS_DE_FORMULA)


def normalizar_email(email: str) -> str:
    """Email inteiro em minúsculas, sem espaços nas pontas."""
    return email.strip().lower()


def _e_ativo(user) -> bool:
    return bool(user.is_authenticated and user.is_active)


def _e_administrador(user) -> bool:
    return _e_ativo(user) and user.perfil == Perfil.ADMINISTRADOR


def _e_professor_aprovado(user) -> bool:
    return (
        _e_ativo(user)
        and user.perfil == Perfil.PROFESSOR
        and user.professor_aprovado_em is not None
    )


# ------------------------------------------------------------------ campus
class CampusQuerySet(models.QuerySet):
    def visiveis_para(self, user) -> "CampusQuerySet":
        if _e_administrador(user) or _e_professor_aprovado(user):
            return self.all()
        return self.none()


class Campus(models.Model):
    nome = models.CharField(_("nome"), max_length=150, unique=True)
    criado_em = models.DateTimeField(_("criado em"), auto_now_add=True)
    atualizado_em = models.DateTimeField(_("atualizado em"), auto_now=True)

    objects = CampusQuerySet.as_manager()

    class Meta:
        db_table = "contas_campus"
        verbose_name = _("campus")
        verbose_name_plural = _("campi")
        ordering = ["nome"]
        constraints = [
            models.CheckConstraint(condition=~models.Q(nome=""), name="contas_campus_nome"),
        ]

    def __str__(self) -> str:
        return self.nome


# ------------------------------------------------------------------- turma
# Sem letras e números que se confundem (O e 0, I e 1), para o aluno digitar.
ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TAMANHO_CODIGO = 8


def gerar_codigo_turma() -> str:
    """Código de entrada que o professor passa aos alunos da turma."""
    return "".join(secrets.choice(ALFABETO_CODIGO) for _posicao in range(TAMANHO_CODIGO))


def normalizar_codigo(codigo: str) -> str:
    return "".join(codigo.split()).upper()


class TurmaQuerySet(models.QuerySet):
    def ativas(self) -> "TurmaQuerySet":
        return self.filter(arquivada_em__isnull=True)

    def visiveis_para(self, user) -> "TurmaQuerySet":
        """Administrador vê todas; professor, as suas; aluno, só aquelas em que já foi
        aprovado. Entrada pendente ou recusada não mostra nada da turma (ADR 0020)."""
        if _e_administrador(user):
            return self.all()
        if _e_professor_aprovado(user):
            return self.filter(professor=user)
        if _e_ativo(user) and user.perfil == Perfil.ALUNO:
            aprovados = VinculoTurma.objects.aprovados().filter(aluno=user)
            return self.filter(pk__in=aprovados.values("turma_id"))
        return self.none()


class Turma(models.Model):
    nome = models.CharField(_("nome"), max_length=100)
    campus = models.ForeignKey(
        Campus, verbose_name=_("campus"), on_delete=models.PROTECT, related_name="turmas"
    )
    # Só professor aprovado pode ser professor da turma. A regra olha outra linha,
    # então fica no serviço e nos testes, não num CHECK (ADR 0018).
    professor = models.ForeignKey(
        "Usuario",
        verbose_name=_("professor"),
        on_delete=models.PROTECT,
        related_name="turmas_lecionadas",
    )
    codigo = models.CharField(
        _("código de entrada"),
        max_length=TAMANHO_CODIGO,
        unique=True,
        default=gerar_codigo_turma,
        editable=False,
    )
    arquivada_em = models.DateTimeField(_("arquivada em"), null=True, blank=True)
    criado_em = models.DateTimeField(_("criado em"), auto_now_add=True)
    atualizado_em = models.DateTimeField(_("atualizado em"), auto_now=True)

    objects = TurmaQuerySet.as_manager()

    class Meta:
        db_table = "contas_turma"
        verbose_name = _("turma")
        verbose_name_plural = _("turmas")
        ordering = ["nome", "id"]
        constraints = [
            models.CheckConstraint(condition=~models.Q(nome=""), name="contas_turma_nome"),
        ]

    def __str__(self) -> str:
        return self.nome

    @property
    def arquivada(self) -> bool:
        return self.arquivada_em is not None


# ----------------------------------------------------------------- usuário
class UsuarioQuerySet(models.QuerySet):
    def visiveis_para(self, user) -> "UsuarioQuerySet":
        """Administrador vê todos; professor aprovado, a si e aos alunos (pendentes ou
        não) das suas turmas; os demais, só a si mesmos. Aluno nunca vê colegas."""
        if _e_administrador(user):
            return self.all()
        if _e_professor_aprovado(user):
            # Subconsulta, e não join: o aluno em duas turmas dele sai uma vez só.
            alunos = VinculoTurma.objects.filter(turma__professor=user).values("aluno_id")
            return self.filter(models.Q(pk=user.pk) | models.Q(perfil=Perfil.ALUNO, pk__in=alunos))
        if _e_ativo(user):
            return self.filter(pk=user.pk)
        return self.none()


class UsuarioManager(BaseUserManager.from_queryset(UsuarioQuerySet)):
    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email: str | None) -> str:
        return normalizar_email(email or "")

    def _criar(self, email: str, password: str | None, **campos) -> "Usuario":
        if not email:
            raise ValueError("O email é obrigatório.")
        usuario = self.model(email=self.normalize_email(email), **campos)
        usuario.set_password(password)
        usuario.full_clean(exclude=["password"])
        usuario.save(using=self._db)
        return usuario

    def create_user(self, email: str, password: str | None = None, **campos) -> "Usuario":
        campos.setdefault("perfil", Perfil.ALUNO)
        campos.setdefault("is_staff", False)
        return self._criar(email, password, **campos)

    def create_superuser(self, email: str, password: str | None = None, **campos) -> "Usuario":
        campos["perfil"] = Perfil.ADMINISTRADOR
        campos["is_staff"] = True
        return self._criar(email, password, **campos)

    def get_by_natural_key(self, username: str) -> "Usuario":
        return self.get(email=normalizar_email(username))


class Usuario(AbstractBaseUser):
    """Um só modelo de usuário, com perfil; sem PermissionsMixin e sem Group (ADR 0018)."""

    # Guardado sempre em minúsculas: com o CHECK abaixo, o UNIQUE do campo vale
    # como UNIQUE (lower(email)) do ADR 0018, e o Django aceita como USERNAME_FIELD.
    email = models.EmailField(
        _("email"),
        max_length=254,
        unique=True,
        error_messages={"unique": _("Já existe uma conta com este email.")},
    )
    nome = models.CharField(_("nome"), max_length=150)
    perfil = models.CharField(
        _("perfil"), max_length=20, choices=Perfil.choices, default=Perfil.ALUNO
    )
    matricula = models.CharField(
        _("matrícula ou SIAPE"), max_length=20, null=True, blank=True, unique=True
    )
    is_active = models.BooleanField(_("ativo"), default=True)
    is_staff = models.BooleanField(_("acessa o admin"), default=False)
    aceitou_termos_em = models.DateTimeField(_("aceitou os termos em"), null=True, blank=True)
    versao_termos = models.CharField(_("versão dos termos"), max_length=20, blank=True)
    # Professor só usa o sistema depois de aprovado pelo administrador (RN15).
    professor_aprovado_em = models.DateTimeField(_("professor aprovado em"), null=True, blank=True)
    criado_em = models.DateTimeField(_("criado em"), auto_now_add=True)
    atualizado_em = models.DateTimeField(_("atualizado em"), auto_now=True)

    objects = UsuarioManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["nome"]

    class Meta:
        db_table = "contas_usuario"
        verbose_name = _("usuário")
        verbose_name_plural = _("usuários")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(email=Lower("email")),
                name="contas_usuario_email_minusculo",
            ),
            models.CheckConstraint(
                condition=models.Q(perfil__in=Perfil.values),
                name="contas_usuario_perfil_valido",
            ),
            models.CheckConstraint(
                condition=models.Q(is_staff=False) | models.Q(perfil=Perfil.ADMINISTRADOR),
                name="contas_usuario_staff_so_administrador",
            ),
            models.CheckConstraint(
                condition=models.Q(aceitou_termos_em__isnull=True) | ~models.Q(versao_termos=""),
                name="contas_usuario_termos_com_versao",
            ),
            models.CheckConstraint(
                condition=models.Q(professor_aprovado_em__isnull=True)
                | models.Q(perfil=Perfil.PROFESSOR),
                name="contas_usuario_aprovacao_so_professor",
            ),
        ]

    def __str__(self) -> str:
        return self.email

    @property
    def professor_pendente(self) -> bool:
        return self.perfil == Perfil.PROFESSOR and self.professor_aprovado_em is None

    def clean(self) -> None:
        super().clean()
        self.email = normalizar_email(self.email)
        self.matricula = normalizar_matricula(self.matricula)

    def save(self, *args, **kwargs) -> None:
        self.email = normalizar_email(self.email)
        self.matricula = normalizar_matricula(self.matricula)
        super().save(*args, **kwargs)


# --------------------------------------------------------- aluno na turma
class VinculoTurmaQuerySet(models.QuerySet):
    def aprovados(self) -> "VinculoTurmaQuerySet":
        return self.filter(aprovada_em__isnull=False)

    def pendentes(self) -> "VinculoTurmaQuerySet":
        return self.filter(aprovada_em__isnull=True)


class VinculoTurma(models.Model):
    """O aluno numa turma (ADR 0049). O pedido cria a linha, e a entrada só vale
    depois que o professor daquela turma aprova (`aprovada_em`, ADR 0020).

    Só aluno tem vínculo: a regra olha outra linha, então fica no serviço (ADR 0018).
    """

    aluno = models.ForeignKey(
        Usuario, verbose_name=_("aluno"), on_delete=models.CASCADE, related_name="vinculos"
    )
    turma = models.ForeignKey(
        Turma, verbose_name=_("turma"), on_delete=models.PROTECT, related_name="vinculos"
    )
    aprovada_em = models.DateTimeField(_("entrada na turma aprovada em"), null=True, blank=True)
    criado_em = models.DateTimeField(_("criado em"), auto_now_add=True)

    objects = VinculoTurmaQuerySet.as_manager()

    class Meta:
        db_table = "contas_vinculo_turma"
        verbose_name = _("vínculo com a turma")
        verbose_name_plural = _("vínculos com turmas")
        ordering = ["turma__nome", "turma_id", "id"]
        constraints = [
            models.UniqueConstraint(fields=["aluno", "turma"], name="contas_vinculo_turma_unico"),
        ]

    def __str__(self) -> str:
        return f"aluno {self.aluno_id}, turma {self.turma_id}"

    @property
    def pendente(self) -> bool:
        return self.aprovada_em is None


# ------------------------------------------------- suspensão e encerramento
class Bloqueio(models.Model):
    """Período em que a conta não entra no sistema (ADR 0061). Sem `fim`, a conta está
    encerrada. É separado de `is_active`, que é a recusa e a anonimização.

    `referencia` é o id do caso que causou o bloqueio, sem FK: contas não conhece o
    módulo de denúncias.
    """

    usuario = models.ForeignKey(
        Usuario, verbose_name=_("usuário"), on_delete=models.CASCADE, related_name="bloqueios"
    )
    referencia = models.BigIntegerField(_("referência"), unique=True)
    inicio = models.DateTimeField(_("início"))
    fim = models.DateTimeField(_("fim"), null=True, blank=True)

    class Meta:
        db_table = "contas_bloqueio"
        verbose_name = _("bloqueio de conta")
        verbose_name_plural = _("bloqueios de conta")

    def __str__(self) -> str:
        return f"bloqueio da conta {self.usuario_id}"
