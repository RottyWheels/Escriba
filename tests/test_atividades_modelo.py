"""Atividades e textos motivadores: restrições do banco (ADR 0018) e escopo
`visiveis_para` (ADR 0017)."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from escriba.atividades.models import (
    TAMANHO_MAXIMO_TEXTO,
    Atividade,
    AtividadeTextoMotivador,
    AtividadeTurma,
    TextoMotivador,
)

from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_texto,
    criar_turma,
)

pytestmark = pytest.mark.django_db
IMAGEM = {
    "imagem_nome": "textos_motivadores/x.png",
    "imagem_tipo": "image/png",
    "imagem_tamanho": 10,
    "imagem_descricao": "Gráfico",
}


def _texto_sem_validar(**campos):
    campos.setdefault("autor", criar_professor())
    campos.setdefault("titulo", "Título")
    with transaction.atomic():
        TextoMotivador.objects.bulk_create([TextoMotivador(**campos)])


def _atividade_sem_validar(**campos):
    agora = timezone.now()
    campos.setdefault("autor", criar_professor())
    campos.setdefault("tema", "Tema")
    campos.setdefault("inicio_em", agora)
    campos.setdefault("prazo_em", agora + timedelta(days=1))
    with transaction.atomic():
        Atividade.objects.bulk_create([Atividade(**campos)])


# ------------------------------------------------------- textos motivadores
def test_texto_aceita_texto_imagem_ou_os_dois():
    _texto_sem_validar(texto="Só texto")
    _texto_sem_validar(**IMAGEM)
    _texto_sem_validar(texto="Os dois", **IMAGEM)
    assert TextoMotivador.objects.count() == 3


def test_banco_recusa_texto_sem_texto_e_sem_imagem():
    with pytest.raises(IntegrityError):
        _texto_sem_validar(texto="")


def test_banco_recusa_texto_sem_titulo():
    with pytest.raises(IntegrityError):
        _texto_sem_validar(titulo="", texto="x")


@pytest.mark.parametrize("campo", list(IMAGEM))
def test_banco_recusa_metadados_de_imagem_pela_metade(campo):
    with pytest.raises(IntegrityError):
        _texto_sem_validar(texto="x", **{**IMAGEM, campo: None})


def test_banco_recusa_tipo_de_imagem_fora_da_lista():
    with pytest.raises(IntegrityError):
        _texto_sem_validar(**{**IMAGEM, "imagem_tipo": "image/svg+xml"})


def test_banco_recusa_texto_longo_demais():
    _texto_sem_validar(texto="a" * TAMANHO_MAXIMO_TEXTO)
    with pytest.raises(IntegrityError):
        _texto_sem_validar(texto="a" * (TAMANHO_MAXIMO_TEXTO + 1))


def test_texto_em_uso_nao_pode_ser_apagado():
    texto = criar_texto()
    criar_atividade(texto.autor, textos=[texto])
    with pytest.raises(ProtectedError):
        texto.delete()


def test_em_uso_iniciado_so_conta_atividade_que_ja_comecou():
    texto = criar_texto()
    assert not texto.em_uso_iniciado()
    agora = timezone.now()
    criar_atividade(
        texto.autor,
        textos=[texto],
        inicio_em=agora + timedelta(days=1),
        prazo_em=agora + timedelta(days=2),
    )
    assert not texto.em_uso_iniciado()
    criar_atividade(texto.autor, textos=[texto])
    assert texto.em_uso_iniciado()


# --------------------------------------------------------------- atividades
def test_banco_recusa_inicio_igual_ou_depois_do_prazo():
    agora = timezone.now()
    with pytest.raises(IntegrityError):
        _atividade_sem_validar(inicio_em=agora, prazo_em=agora)
    with pytest.raises(IntegrityError):
        _atividade_sem_validar(inicio_em=agora, prazo_em=agora - timedelta(hours=1))


def test_banco_recusa_atividade_sem_tema():
    with pytest.raises(IntegrityError):
        _atividade_sem_validar(tema="")


def test_banco_recusa_turma_repetida_na_atividade():
    atividade = criar_atividade()
    turma = atividade.turmas.get()
    with pytest.raises(IntegrityError), transaction.atomic():
        AtividadeTurma.objects.create(atividade=atividade, turma=turma)


def test_banco_recusa_texto_repetido_na_atividade():
    atividade = criar_atividade()
    texto = atividade.textos.get()
    with pytest.raises(IntegrityError), transaction.atomic():
        AtividadeTextoMotivador.objects.create(atividade=atividade, texto=texto, ordem=2)


def test_ordem_dos_textos_e_unica_mas_adiavel():
    autor = criar_professor()
    primeiro, segundo = criar_texto(autor), criar_texto(autor)
    atividade = criar_atividade(autor, textos=[primeiro, segundo])
    # Trocar a ordem passa pela repetição no meio do caminho: a checagem é no fim.
    with transaction.atomic():
        AtividadeTextoMotivador.objects.filter(texto=primeiro).update(ordem=2)
        AtividadeTextoMotivador.objects.filter(texto=segundo).update(ordem=1)
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute("SET CONSTRAINTS ALL DEFERRED")
    assert list(atividade.textos_em_ordem()) == [segundo, primeiro]

    with transaction.atomic():
        AtividadeTextoMotivador.objects.filter(texto=primeiro).update(ordem=1)
        with pytest.raises(IntegrityError), connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        transaction.set_rollback(True)


def test_situacao_da_atividade():
    agora = timezone.now()
    atividade = criar_atividade(inicio_em=agora, prazo_em=agora + timedelta(days=1))
    assert atividade.situacao(agora - timedelta(seconds=1)) == "agendada"
    assert atividade.situacao(agora) == "aberta"
    assert atividade.situacao(agora + timedelta(days=1)) == "encerrada"
    assert str(atividade) == atividade.tema
    assert str(atividade.textos.get()) == atividade.textos.get().titulo


def test_apagar_turma_apaga_so_o_vinculo():
    atividade = criar_atividade()
    outra = criar_turma(atividade.autor)
    AtividadeTurma.objects.create(atividade=atividade, turma=outra)
    outra.delete()
    assert list(atividade.turmas.all()) != []
    assert Atividade.objects.filter(pk=atividade.pk).exists()


# ------------------------------------------------------------------ escopo
def test_professor_ve_as_suas_e_as_das_turmas_dele():
    autor = criar_professor()
    minha = criar_atividade(autor)
    outro = criar_professor()
    de_outro = criar_atividade(outro)
    assert list(Atividade.objects.visiveis_para(autor)) == [minha]
    assert list(Atividade.objects.visiveis_para(outro)) == [de_outro]


def test_acesso_segue_o_professor_atual_da_turma():
    """Regra decidida 4 (ADR 0018): o autor não muda; quem lê é o professor atual."""
    autor, novo = criar_professor(), criar_professor()
    turma = criar_turma(autor)
    atividade = criar_atividade(autor, turmas=[turma])
    turma.professor = novo
    turma.save()
    assert atividade in Atividade.objects.visiveis_para(novo)
    assert atividade in Atividade.objects.visiveis_para(autor)
    assert atividade.textos.get() in TextoMotivador.objects.visiveis_para(novo)


def test_aluno_ve_so_as_iniciadas_da_turma_aprovada():
    turma = criar_turma()
    agora = timezone.now()
    aberta = criar_atividade(turma.professor, turmas=[turma])
    agendada = criar_atividade(
        turma.professor,
        turmas=[turma],
        inicio_em=agora + timedelta(days=1),
        prazo_em=agora + timedelta(days=2),
    )
    criar_atividade()  # de outra turma
    aluno = criar_aluno(turma)
    assert list(Atividade.objects.visiveis_para(aluno)) == [aberta]
    assert list(TextoMotivador.objects.visiveis_para(aluno)) == [aberta.textos.get()]
    assert agendada.textos.get() not in TextoMotivador.objects.visiveis_para(aluno)


@pytest.mark.parametrize(
    "fabrica",
    [
        lambda turma: criar_aluno(turma, aprovado=False),
        lambda turma: criar_aluno(),
        lambda turma: criar_administrador(),
        lambda turma: criar_professor(aprovado=False),
        lambda turma: AnonymousUser(),
    ],
    ids=["aluno_pendente", "aluno_sem_turma", "administrador", "professor_pendente", "anonimo"],
)
def test_quem_nao_tem_acesso_nao_ve_nada(fabrica):
    """RN04: aluno pendente ou recusado não vê nada; administrador também não."""
    turma = criar_turma()
    criar_atividade(turma.professor, turmas=[turma])
    usuario = fabrica(turma)
    assert not Atividade.objects.visiveis_para(usuario).exists()
    assert not TextoMotivador.objects.visiveis_para(usuario).exists()


def test_texto_do_banco_pessoal_so_o_autor_ve():
    texto = criar_texto()
    assert list(TextoMotivador.objects.visiveis_para(texto.autor)) == [texto]
    assert not TextoMotivador.objects.visiveis_para(criar_professor()).exists()
