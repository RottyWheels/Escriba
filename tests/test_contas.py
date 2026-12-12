"""Usuário customizado com login por email (ADR 0017 e 0018)."""

import pytest
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from redawrite.contas.models import Perfil, normalizar_matricula

pytestmark = pytest.mark.django_db
Usuario = get_user_model()
SENHA = "senha de teste"  # só para os testes


def test_modelo_de_usuario_e_o_do_projeto():
    assert Usuario._meta.label == "contas.Usuario"
    assert Usuario._meta.db_table == "contas_usuario"
    assert Usuario.USERNAME_FIELD == "email"


def test_login_por_email_sem_diferenciar_maiusculas():
    Usuario.objects.create_user("Ana@Escola.edu.br", SENHA, nome="Ana")
    assert authenticate(username="ana@escola.edu.br", password=SENHA)


def test_aluno_e_o_perfil_padrao():
    usuario = Usuario.objects.create_user("a@x.com", SENHA, nome="A")
    assert usuario.perfil == Perfil.ALUNO
    assert not usuario.is_staff
    assert not usuario.has_perm("qualquer")


def test_superusuario_e_administrador():
    admin = Usuario.objects.create_superuser("adm@x.com", SENHA, nome="Adm")
    assert admin.perfil == Perfil.ADMINISTRADOR
    assert admin.is_staff
    assert admin.has_perm("qualquer")
    assert admin.has_module_perms("contas")


def test_email_e_obrigatorio():
    with pytest.raises(ValueError, match="email"):
        Usuario.objects.create_user("", SENHA, nome="X")


def test_email_guardado_em_minusculas():
    usuario = Usuario.objects.create_user("  Ana@Escola.EDU.br ", SENHA, nome="A")
    usuario.refresh_from_db()
    assert usuario.email == "ana@escola.edu.br"


def test_banco_recusa_email_com_maiusculas():
    # bulk_create não chama save(): só o CHECK do banco segura.
    with pytest.raises(IntegrityError), transaction.atomic():
        Usuario.objects.bulk_create([Usuario(email="ANA@x.com", nome="Outra")])


def test_banco_recusa_email_repetido():
    Usuario.objects.create_user("ana@x.com", SENHA, nome="Ana")
    with pytest.raises(IntegrityError), transaction.atomic():
        Usuario.objects.bulk_create([Usuario(email="ana@x.com", nome="Outra")])


def test_email_repetido_falha_na_validacao():
    Usuario.objects.create_user("ana@x.com", SENHA, nome="Ana")
    with pytest.raises(ValidationError):
        Usuario.objects.create_user("ANA@x.com", SENHA, nome="Outra")


def test_banco_recusa_staff_que_nao_e_administrador():
    with pytest.raises(IntegrityError), transaction.atomic():
        Usuario.objects.bulk_create(
            [Usuario(email="p@x.com", nome="P", perfil=Perfil.PROFESSOR, is_staff=True)]
        )


def test_banco_recusa_perfil_invalido():
    with pytest.raises(IntegrityError), transaction.atomic():
        Usuario.objects.bulk_create([Usuario(email="z@x.com", nome="Z", perfil="hacker")])


def test_banco_recusa_termos_sem_versao():
    from django.utils import timezone

    with pytest.raises(IntegrityError), transaction.atomic():
        Usuario.objects.bulk_create(
            [Usuario(email="t@x.com", nome="T", aceitou_termos_em=timezone.now())]
        )


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [(" 2023 abc 01 ", "2023ABC01"), ("", None), ("   ", None), (None, None)],
)
def test_normalizar_matricula(entrada, esperado):
    assert normalizar_matricula(entrada) == esperado


def test_matricula_normalizada_ao_salvar():
    usuario = Usuario.objects.create_user("m@x.com", SENHA, nome="M", matricula=" 20231 ab ")
    usuario.refresh_from_db()
    assert usuario.matricula == "20231AB"
    assert str(usuario) == "m@x.com"


def test_argon2_com_19_mib():
    from redawrite.contas.hashers import Argon2RedaWriteHasher

    hasher = Argon2RedaWriteHasher()
    codificado = hasher.encode(SENHA, hasher.salt())
    assert codificado.startswith("argon2$argon2id$")
    assert "m=19456,t=2,p=1" in codificado
    assert hasher.verify(SENHA, codificado)
