"""Campus, turma e vínculo aluno-turma: restrições do banco e escopo
`visiveis_para` (ADR 0017, 0018 e 0020)."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import IntegrityError, transaction
from django.utils import timezone

from redawrite.contas.models import (
    ALFABETO_CODIGO,
    Campus,
    Turma,
    gerar_codigo_turma,
    normalizar_codigo,
)

from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_campus,
    criar_professor,
    criar_turma,
)

pytestmark = pytest.mark.django_db
Usuario = get_user_model()


def _salvar_sem_validar(**campos):
    """bulk_create não chama save() nem full_clean(): só o banco segura."""
    with transaction.atomic():
        Usuario.objects.bulk_create([Usuario(**campos)])


# ------------------------------------------------------------ restrições
def test_banco_recusa_turma_aprovada_sem_turma():
    with pytest.raises(IntegrityError):
        _salvar_sem_validar(email="a@x.com", nome="A", turma_aprovada_em=timezone.now())


def test_banco_recusa_turma_para_quem_nao_e_aluno():
    turma = criar_turma()
    with pytest.raises(IntegrityError):
        _salvar_sem_validar(email="p@x.com", nome="P", perfil="professor", turma=turma)


def test_banco_recusa_aprovacao_de_professor_em_aluno():
    with pytest.raises(IntegrityError):
        _salvar_sem_validar(email="a@x.com", nome="A", professor_aprovado_em=timezone.now())


def test_banco_recusa_turma_e_campus_sem_nome():
    with pytest.raises(IntegrityError), transaction.atomic():
        Campus.objects.bulk_create([Campus(nome="")])
    professor = criar_professor()
    with pytest.raises(IntegrityError), transaction.atomic():
        Turma.objects.bulk_create([Turma(nome="", campus=criar_campus(), professor=professor)])


def test_turma_com_alunos_nao_pode_ser_apagada():
    turma = criar_turma()
    criar_aluno(turma)
    with pytest.raises(IntegrityError), transaction.atomic():
        turma.delete()


def test_codigo_da_turma_e_gerado_e_unico():
    turma = criar_turma()
    assert len(turma.codigo) == 8
    assert set(turma.codigo) <= set(ALFABETO_CODIGO)
    assert gerar_codigo_turma() != gerar_codigo_turma()
    with pytest.raises(IntegrityError), transaction.atomic():
        Turma.objects.bulk_create(
            [Turma(nome="X", campus=turma.campus, professor=turma.professor, codigo=turma.codigo)]
        )


def test_normalizar_codigo():
    assert normalizar_codigo(" ab cd 23 ") == "ABCD23"


def test_estado_do_usuario():
    turma = criar_turma(nome="1º ano A")
    pendente = criar_aluno(turma, aprovado=False)
    assert pendente.entrada_pendente
    assert not criar_aluno(turma).entrada_pendente
    assert criar_professor(aprovado=False).professor_pendente
    assert not criar_professor().professor_pendente
    assert str(turma) == "1º ano A"
    assert str(turma.campus).startswith("Campus")
    assert not turma.arquivada
    assert criar_turma(arquivada=True).arquivada


# --------------------------------------------------------- visiveis_para
@pytest.fixture
def cenario():
    professor = criar_professor()
    turma = criar_turma(professor)
    outra = criar_turma()
    return {
        "professor": professor,
        "turma": turma,
        "outra": outra,
        "aluno": criar_aluno(turma),
        "pendente": criar_aluno(turma, aprovado=False),
        "aluno_outra": criar_aluno(outra),
        "sem_turma": criar_aluno(),
        "professor_pendente": criar_professor(aprovado=False),
        "admin": criar_administrador(),
    }


def test_turmas_visiveis(cenario):
    c = cenario
    todas = set(Turma.objects.all())
    assert set(Turma.objects.visiveis_para(c["admin"])) == todas
    assert set(Turma.objects.visiveis_para(c["professor"])) == {c["turma"]}
    assert set(Turma.objects.visiveis_para(c["aluno"])) == {c["turma"]}
    # Entrada pendente, sem turma, professor pendente e anônimo não veem nada (ADR 0020).
    for usuario in (c["pendente"], c["sem_turma"], c["professor_pendente"], AnonymousUser()):
        assert not Turma.objects.visiveis_para(usuario).exists()


def test_usuario_inativo_nao_ve_nada(cenario):
    admin = cenario["admin"]
    admin.is_active = False
    assert not Turma.objects.visiveis_para(admin).exists()
    assert not Usuario.objects.visiveis_para(admin).exists()


def test_usuarios_visiveis(cenario):
    c = cenario
    assert Usuario.objects.visiveis_para(c["admin"]).count() == Usuario.objects.count()
    assert set(Usuario.objects.visiveis_para(c["professor"])) == {
        c["professor"],
        c["aluno"],
        c["pendente"],
    }
    # Aluno nunca vê colegas.
    assert set(Usuario.objects.visiveis_para(c["aluno"])) == {c["aluno"]}
    assert set(Usuario.objects.visiveis_para(c["professor_pendente"])) == {c["professor_pendente"]}
    assert not Usuario.objects.visiveis_para(AnonymousUser()).exists()


def test_campi_visiveis(cenario):
    c = cenario
    assert Campus.objects.visiveis_para(c["admin"]).count() == Campus.objects.count()
    assert Campus.objects.visiveis_para(c["professor"]).count() == Campus.objects.count()
    assert not Campus.objects.visiveis_para(c["aluno"]).exists()
    assert not Campus.objects.visiveis_para(c["professor_pendente"]).exists()


def test_turmas_ativas():
    ativa = criar_turma()
    criar_turma(arquivada=True)
    assert list(Turma.objects.ativas()) == [ativa]
