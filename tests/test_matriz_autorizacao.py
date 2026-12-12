"""Matriz de autorização (ADR 0016 e 0017): perfil x view -> código HTTP.

302 para o login quando anônimo; 403 para perfil sem permissão ou ação proibida;
404 para objeto fora do escopo `visiveis_para`. Toda rota do módulo contas tem
de estar na matriz; o teste de test_politicas.py confere as demais.
"""

import pytest
from django.urls import reverse

from redawrite.contas.urls import urlpatterns as rotas_de_contas

from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_professor,
    criar_turma,
)

pytestmark = pytest.mark.django_db

PERFIS = [
    "anonimo",
    "aluno_sem_turma",
    "aluno_pendente",
    "aluno",
    "professor_pendente",
    "professor",
    "outro_professor",
    "administrador",
]


def _matriz(padrao: int, **excecoes: int) -> dict[str, int]:
    """Código esperado por perfil: anônimo vai para o login (302), os demais usam o
    padrão, salvo as exceções."""
    return {"anonimo": 302, **dict.fromkeys(PERFIS[1:], padrao), **excecoes}


SO_PROFESSOR = _matriz(403, professor=200, outro_professor=200)
DA_TURMA = _matriz(403, professor=200, outro_professor=404)
ACAO_NA_TURMA = _matriz(403, professor=302, outro_professor=404)
SO_ADMIN = _matriz(403, administrador=200)
ACAO_DO_ADMIN = _matriz(403, administrador=302)

# (nome da rota, argumentos a partir do cenário, método, códigos por perfil)
MATRIZ = [
    ("termos", lambda c: [], "get", _matriz(200, anonimo=200)),
    ("painel", lambda c: [], "get", _matriz(200)),
    # Exclusão: quem pode é mandado reautenticar (302); o administrador, não (403).
    ("excluir_conta", lambda c: [], "get", _matriz(302, administrador=403)),
    ("pedir_turma", lambda c: [], "get", _matriz(403, aluno_sem_turma=200)),
    ("turma_lista", lambda c: [], "get", SO_PROFESSOR),
    ("turma_criar", lambda c: [], "get", SO_PROFESSOR),
    ("turma_detalhe", lambda c: [c["turma"].pk], "get", DA_TURMA),
    ("turma_editar", lambda c: [c["turma"].pk], "get", DA_TURMA),
    ("turma_arquivar", lambda c: [c["turma"].pk], "get", DA_TURMA),
    ("turma_excluir", lambda c: [c["turma"].pk], "get", DA_TURMA),
    (
        "turma_aprovar_aluno",
        lambda c: [c["turma"].pk, c["aluno_pendente"].pk],
        "post",
        ACAO_NA_TURMA,
    ),
    (
        "turma_recusar_aluno",
        lambda c: [c["turma"].pk, c["aluno_pendente"].pk],
        "post",
        ACAO_NA_TURMA,
    ),
    ("turma_remover_aluno", lambda c: [c["turma"].pk, c["aluno"].pk], "post", ACAO_NA_TURMA),
    ("professores_pendentes", lambda c: [], "get", SO_ADMIN),
    ("professor_aprovar", lambda c: [c["professor_pendente"].pk], "post", ACAO_DO_ADMIN),
    ("professor_recusar", lambda c: [c["professor_pendente"].pk], "post", ACAO_DO_ADMIN),
    ("alunos", lambda c: [], "get", SO_ADMIN),
    ("aluno_alterar_turma", lambda c: [c["aluno"].pk], "get", SO_ADMIN),
]

# Objetos fora do escopo, para perfis que teriam acesso à rota.
FORA_DO_ESCOPO = [
    # aluno de outra turma, pela turma do professor
    ("turma_aprovar_aluno", lambda c: [c["turma"].pk, c["aluno_de_outra"].pk], "professor"),
    ("turma_remover_aluno", lambda c: [c["turma"].pk, c["aluno_de_outra"].pk], "professor"),
    # turma que não existe
    ("turma_detalhe", lambda c: [999_999], "professor"),
    # o alvo não é professor nem aluno, conforme a rota
    ("professor_aprovar", lambda c: [c["aluno"].pk], "administrador"),
    ("aluno_alterar_turma", lambda c: [c["professor"].pk], "administrador"),
]


@pytest.fixture
def cenario():
    professor = criar_professor()
    outro_professor = criar_professor()
    turma = criar_turma(professor)
    outra_turma = criar_turma(outro_professor)
    return {
        "anonimo": None,
        "aluno_sem_turma": criar_aluno(),
        "aluno_pendente": criar_aluno(turma, aprovado=False),
        "aluno": criar_aluno(turma),
        "aluno_de_outra": criar_aluno(outra_turma),
        "professor_pendente": criar_professor(aprovado=False),
        "professor": professor,
        "outro_professor": outro_professor,
        "administrador": criar_administrador(),
        "turma": turma,
    }


def _requisitar(client, entrar, cenario, perfil, rota, argumentos, metodo):
    if cenario[perfil] is not None:
        client = entrar(cenario[perfil])
    url = reverse(f"contas:{rota}", args=argumentos(cenario))
    return getattr(client, metodo)(url)


@pytest.mark.parametrize("perfil", PERFIS)
@pytest.mark.parametrize(("rota", "argumentos", "metodo", "esperado"), MATRIZ, ids=lambda x: x)
def test_matriz(client, entrar, cenario, perfil, rota, argumentos, metodo, esperado):
    resposta = _requisitar(client, entrar, cenario, perfil, rota, argumentos, metodo)
    assert resposta.status_code == esperado[perfil]
    if perfil == "anonimo" and esperado[perfil] == 302:
        assert resposta["Location"].startswith(reverse("account_login"))


@pytest.mark.parametrize(("rota", "argumentos", "perfil"), FORA_DO_ESCOPO)
def test_objeto_fora_do_escopo_da_404(client, entrar, cenario, rota, argumentos, perfil):
    metodo = next(m for nome, _, m, _ in MATRIZ if nome == rota)
    resposta = _requisitar(client, entrar, cenario, perfil, rota, argumentos, metodo)
    assert resposta.status_code == 404


def test_acao_que_muda_estado_nao_aceita_get(entrar, cenario):
    cliente = entrar(cenario["professor"])
    url = reverse("contas:turma_aprovar_aluno", args=[cenario["turma"].pk, cenario["aluno"].pk])
    assert cliente.get(url).status_code == 405


def test_toda_rota_de_contas_esta_na_matriz():
    na_matriz = {rota for rota, *_ in MATRIZ}
    faltando = {padrao.name for padrao in rotas_de_contas} - na_matriz
    assert faltando == set(), f"Rotas sem linha na matriz de autorização: {sorted(faltando)}"
    assert all(set(esperado) == set(PERFIS) for *_, esperado in MATRIZ)
