"""Modelos do módulo contas. Uso interno: outros módulos usam servicos.py.

O usuário customizado entra antes da primeira migração (ADR 0017 e 0018).
Turma, campus e o vínculo aluno-turma (`turma_id`, `turma_aprovada_em`) chegam
quando o módulo for implementado.
"""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower


class Perfil(models.TextChoices):
    ALUNO = "aluno", "Aluno"
    PROFESSOR = "professor", "Professor"
    ADMINISTRADOR = "administrador", "Administrador"


def normalizar_matricula(matricula: str | None) -> str | None:
    """Tira os espaços e põe em maiúsculas; vazio vira nulo (ADR 0018)."""
    if matricula is None:
        return None
    normalizada = "".join(matricula.split()).upper()
    return normalizada or None


def normalizar_email(email: str) -> str:
    """Email inteiro em minúsculas, sem espaços nas pontas."""
    return email.strip().lower()


class UsuarioManager(BaseUserManager["Usuario"]):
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
        "email",
        max_length=254,
        unique=True,
        error_messages={"unique": "Já existe uma conta com este email."},
    )
    nome = models.CharField("nome", max_length=150)
    perfil = models.CharField("perfil", max_length=20, choices=Perfil.choices, default=Perfil.ALUNO)
    matricula = models.CharField(
        "matrícula ou SIAPE", max_length=20, null=True, blank=True, unique=True
    )
    is_active = models.BooleanField("ativo", default=True)
    is_staff = models.BooleanField("acessa o admin", default=False)
    aceitou_termos_em = models.DateTimeField("aceitou os termos em", null=True, blank=True)
    versao_termos = models.CharField("versão dos termos", max_length=20, blank=True)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizado em", auto_now=True)

    objects = UsuarioManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["nome"]

    class Meta:
        db_table = "contas_usuario"
        verbose_name = "usuário"
        verbose_name_plural = "usuários"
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
        ]

    def __str__(self) -> str:
        return self.email

    def clean(self) -> None:
        super().clean()
        self.email = normalizar_email(self.email)
        self.matricula = normalizar_matricula(self.matricula)

    def save(self, *args, **kwargs) -> None:
        self.email = normalizar_email(self.email)
        self.matricula = normalizar_matricula(self.matricula)
        super().save(*args, **kwargs)

    # O admin do Django pede estes métodos; sem PermissionsMixin, quem acessa
    # o admin é só o administrador ativo (ADR 0018).
    def has_perm(self, perm: str, obj: object = None) -> bool:
        return self.is_active and self.is_staff and self.perfil == Perfil.ADMINISTRADOR

    def has_module_perms(self, app_label: str) -> bool:
        return self.has_perm(app_label)
