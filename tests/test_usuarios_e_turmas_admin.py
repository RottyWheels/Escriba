"""Consulta de professores, turmas e contas pelo administrador (ADR 0048)."""

import pytest
from django.urls import reverse

from escriba.nucleo.models import EventoAuditoria, TipoEvento

from .fabricas import (
    ativar_mfa,
    criar_administrador,
    criar_aluno,
    criar_atividade,
    criar_campus,
    criar_professor,
    criar_turma,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def cliente(entrar):
    return entrar(criar_administrador())


def _pagina(cliente, rota, *args, **parametros):
    resposta = cliente.get(reverse(rota, args=args), parametros)
    assert resposta.status_code == 200
    return resposta.content.decode()


def test_lista_de_professores_busca_e_omite_a_conta_excluida(cliente):
    aprovado = criar_professor(nome="Ana Aprovada", matricula="SIAPE1")
    criar_professor(nome="Paulo Pendente", aprovado=False)
    criar_professor(nome="Conta excluída", email="anonimo-9@anonimo.invalid", is_active=False)
    criar_aluno(nome="Alice Aluna")

    pagina = _pagina(cliente, "contas:professor_lista")
    assert "Ana Aprovada" in pagina
    assert "Aguardando aprovação" in pagina
    assert "anonimo.invalid" not in pagina
    assert "Alice Aluna" not in pagina
    assert reverse("contas:conta_detalhe", args=[aprovado.pk]) in pagina

    pagina = _pagina(cliente, "contas:professor_lista", q="siape1")
    assert "Ana Aprovada" in pagina
    assert "Paulo Pendente" not in pagina


def test_lista_de_turmas_filtra_por_campus_e_arquivadas(cliente):
    salvador, irece = criar_campus("Salvador"), criar_campus("Irecê")
    criar_turma(nome="Turma Azul", campus=salvador)
    criar_turma(nome="Turma Verde", campus=irece)
    criar_turma(nome="Turma Antiga", campus=salvador, arquivada=True)

    def nomes(**filtros):
        pagina = _pagina(cliente, "contas:turmas_do_admin", **filtros)
        return {n for n in ("Turma Azul", "Turma Verde", "Turma Antiga") if n in pagina}

    assert nomes() == {"Turma Azul", "Turma Verde"}
    assert nomes(campus=salvador.pk) == {"Turma Azul"}
    assert nomes(campus=salvador.pk, situacao="todas") == {"Turma Azul", "Turma Antiga"}
    assert nomes(situacao="arquivadas") == {"Turma Antiga"}
    assert nomes(campus=999999) == set()


def test_detalhe_do_aluno_mostra_turma_mfa_e_atalhos(cliente):
    turma = criar_turma(nome="Turma Azul")
    aluno = criar_aluno(turma, aprovado=False, matricula="MAT1")

    pagina = _pagina(cliente, "contas:conta_detalhe", aluno.pk)
    for texto in (aluno.email, "MAT1", "Turma Azul", "Aguardando o professor", "Não ativada"):
        assert texto in pagina
    assert reverse("contas:aluno_alterar_turma", args=[aluno.pk]) in pagina
    assert reverse("denuncias:dados_conta", args=[aluno.pk]) in pagina


def test_detalhe_do_professor_pendente_oferece_a_decisao(cliente):
    professor = criar_professor(aprovado=False)
    pagina = _pagina(cliente, "contas:conta_detalhe", professor.pk)
    assert reverse("contas:professor_aprovar", args=[professor.pk]) in pagina

    ativar_mfa(professor)
    professor.professor_aprovado_em = professor.criado_em
    professor.save()
    pagina = _pagina(cliente, "contas:conta_detalhe", professor.pk)
    assert reverse("contas:professor_aprovar", args=[professor.pk]) not in pagina
    assert "Não ativada" not in pagina


def test_detalhe_nao_mostra_conteudo_de_atividades(cliente):
    professor = criar_professor()
    turma = criar_turma(professor, nome="Turma Azul")
    atividade = criar_atividade(professor, turmas=[turma])

    pagina = _pagina(cliente, "contas:conta_detalhe", professor.pk)
    assert "Turma Azul" in pagina
    assert atividade.tema not in pagina


def test_conta_excluida_nao_tem_acoes(cliente):
    conta = criar_professor(
        nome="Conta excluída", email="anonimo-9@anonimo.invalid", is_active=False
    )
    pagina = _pagina(cliente, "contas:conta_detalhe", conta.pk)
    assert "os dados pessoais foram apagados" in pagina
    assert "anonimo.invalid" not in pagina
    assert reverse("denuncias:dados_conta", args=[conta.pk]) not in pagina


def test_abrir_o_cadastro_de_uma_conta_vai_para_a_auditoria(entrar):
    admin = criar_administrador()
    aluno = criar_aluno()
    cliente = entrar(admin)
    _pagina(cliente, "contas:conta_detalhe", aluno.pk)
    (evento,) = EventoAuditoria.objects.filter(tipo=TipoEvento.CONTA_CONSULTADA)
    assert (evento.ator_id, evento.alvo_tipo, evento.alvo_id) == (
        admin.pk,
        "contas.usuario",
        aluno.pk,
    )


def test_cadastro_negado_ou_inexistente_nao_registra_consulta(entrar):
    aluno = criar_aluno()
    url = reverse("contas:conta_detalhe", args=[aluno.pk])
    assert entrar(criar_professor()).get(url).status_code == 403
    admin = entrar(criar_administrador())
    assert admin.get(reverse("contas:conta_detalhe", args=[999999])).status_code == 404
    assert not EventoAuditoria.objects.filter(tipo=TipoEvento.CONTA_CONSULTADA).exists()
