"""Fluxos completos pelas telas: turmas, pedidos de entrada, aprovação de professor,
troca de turma e exclusão de conta (ADR 0017, 0018 e 0020)."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from escriba.contas.models import Turma
from escriba.nucleo.models import EventoAuditoria

from .fabricas import (
    SENHA,
    criar_administrador,
    criar_aluno,
    criar_atividade,
    criar_campus,
    criar_professor,
    criar_turma,
    vincular,
)

pytestmark = pytest.mark.django_db
Usuario = get_user_model()


def _mensagens(resposta):
    return [str(m) for m in resposta.context["messages"]]


# ----------------------------------------------------------------- turmas
def test_professor_cria_turma(entrar):
    professor = criar_professor()
    campus = criar_campus("Salvador")
    cliente = entrar(professor)
    resposta = cliente.post(
        reverse("contas:turma_criar"), {"nome": "3º ano B", "campus": campus.pk}, follow=True
    )
    turma = Turma.objects.get()
    assert (turma.nome, turma.campus, turma.professor) == ("3º ano B", campus, professor)
    assert resposta.redirect_chain[-1][0] == reverse("contas:turma_detalhe", args=[turma.pk])
    assert turma.codigo in resposta.content.decode()
    # A lista e o painel mostram a turma.
    assert "3º ano B" in cliente.get(reverse("contas:turma_lista")).content.decode()
    assert "3º ano B" in cliente.get(reverse("contas:painel")).content.decode()


def test_professor_nao_escolhe_campo_fora_da_lista(entrar):
    cliente = entrar(criar_professor())
    resposta = cliente.post(reverse("contas:turma_criar"), {"nome": "X", "campus": 999})
    assert resposta.status_code == 200
    assert "campus" in resposta.context["form"].errors


def test_professor_edita_turma(entrar):
    turma = criar_turma()
    cliente = entrar(turma.professor)
    resposta = cliente.post(
        reverse("contas:turma_editar", args=[turma.pk]),
        {"nome": "Novo nome", "campus": turma.campus.pk},
    )
    assert resposta.status_code == 302
    turma.refresh_from_db()
    assert turma.nome == "Novo nome"


def test_turma_arquivada_nao_e_editada(entrar):
    turma = criar_turma(arquivada=True)
    cliente = entrar(turma.professor)
    assert cliente.get(reverse("contas:turma_editar", args=[turma.pk])).status_code == 403
    assert cliente.post(reverse("contas:turma_arquivar", args=[turma.pk])).status_code == 403
    # Mas continua visível para o professor.
    assert cliente.get(reverse("contas:turma_detalhe", args=[turma.pk])).status_code == 200


def test_professor_arquiva_turma(entrar):
    turma = criar_turma()
    cliente = entrar(turma.professor)
    assert cliente.get(reverse("contas:turma_arquivar", args=[turma.pk])).status_code == 200
    resposta = cliente.post(reverse("contas:turma_arquivar", args=[turma.pk]), follow=True)
    turma.refresh_from_db()
    assert turma.arquivada
    assert "Turma arquivada." in _mensagens(resposta)


def test_professor_exclui_turma_vazia_mas_nao_com_alunos(entrar):
    cheia, vazia = criar_turma(), None
    criar_aluno(cheia, aprovado=False)
    cliente = entrar(cheia.professor)
    resposta = cliente.post(reverse("contas:turma_excluir", args=[cheia.pk]), follow=True)
    assert Turma.objects.filter(pk=cheia.pk).exists()
    assert any("Arquive" in m for m in _mensagens(resposta))
    vazia = criar_turma(cheia.professor)
    resposta = cliente.post(reverse("contas:turma_excluir", args=[vazia.pk]))
    assert resposta["Location"] == reverse("contas:turma_lista")
    assert not Turma.objects.filter(pk=vazia.pk).exists()


# ------------------------------------------------------ entrada na turma
def test_aluno_pede_entrada_e_professor_aprova(client, entrar):
    turma = criar_turma(nome="Turma Secreta")
    aluno = criar_aluno()
    entrar(aluno)
    resposta = client.post(reverse("contas:pedir_turma"), {"codigo": turma.codigo.lower()})
    assert resposta["Location"] == reverse("contas:painel")
    painel = client.get(reverse("contas:painel")).content.decode()
    assert "aguardando a aprovação do professor" in painel
    # Entrada pendente não mostra nada da turma (ADR 0020).
    assert "Turma Secreta" not in painel
    # Com pedido pendente, pode pedir outra turma (ADR 0049).
    assert client.get(reverse("contas:pedir_turma")).status_code == 200

    entrar(turma.professor)
    detalhe = client.get(reverse("contas:turma_detalhe", args=[turma.pk])).content.decode()
    assert aluno.nome in detalhe
    client.post(reverse("contas:turma_aprovar_aluno", args=[turma.pk, aluno.pk]))
    assert aluno.vinculos.get().aprovada_em is not None

    entrar(aluno)
    assert "Turma Secreta" in client.get(reverse("contas:painel")).content.decode()


def test_codigo_invalido_mostra_erro(entrar):
    cliente = entrar(criar_aluno())
    resposta = cliente.post(reverse("contas:pedir_turma"), {"codigo": "XXXXXXXX"})
    assert resposta.status_code == 200
    assert "código" in str(resposta.context["form"].errors["codigo"])


def test_limite_de_tentativas_do_codigo_da_turma_por_aluno(entrar):
    aluno = criar_aluno()
    cliente = entrar(aluno)
    for _vez in range(10):
        cliente.post(reverse("contas:pedir_turma"), {"codigo": "XXXXXXXX"})
    resposta = cliente.post(reverse("contas:pedir_turma"), {"codigo": "XXXXXXXX"}, follow=True)
    assert "Muitas tentativas seguidas" in resposta.content.decode()
    # O código certo também espera: o limite conta as tentativas, não os erros.
    turma = criar_turma()
    cliente.post(reverse("contas:pedir_turma"), {"codigo": turma.codigo})
    assert not aluno.vinculos.exists()


def test_outro_aluno_nao_paga_pelo_limite_do_colega(entrar):
    cliente = entrar(criar_aluno())
    for _vez in range(11):
        cliente.post(reverse("contas:pedir_turma"), {"codigo": "XXXXXXXX"})
    turma = criar_turma()
    outro = criar_aluno()
    cliente = entrar(outro)
    cliente.post(reverse("contas:pedir_turma"), {"codigo": turma.codigo})
    assert outro.vinculos.get().turma == turma


def test_professor_recusa_e_remove(entrar):
    turma = criar_turma()
    pendente, aprovado = criar_aluno(turma, aprovado=False), criar_aluno(turma)
    cliente = entrar(turma.professor)
    cliente.post(reverse("contas:turma_recusar_aluno", args=[turma.pk, pendente.pk]))
    cliente.post(reverse("contas:turma_remover_aluno", args=[turma.pk, aprovado.pk]))
    assert not pendente.vinculos.exists()
    assert not aprovado.vinculos.exists()
    tipos = EventoAuditoria.objects.exclude(tipo="login").order_by("id")
    assert list(tipos.values_list("tipo", flat=True)) == [
        "aluno_turma_recusada",
        "aluno_turma_removida",
    ]


def test_decisao_invalida_vira_mensagem(entrar):
    turma = criar_turma()
    aprovado = criar_aluno(turma)
    cliente = entrar(turma.professor)
    resposta = cliente.post(
        reverse("contas:turma_aprovar_aluno", args=[turma.pk, aprovado.pk]), follow=True
    )
    assert any("já foi aprovada" in m for m in _mensagens(resposta))


def test_aluno_com_turma_entra_em_outra(entrar):
    antiga = criar_turma(nome="Turma Antiga")
    aluno = criar_aluno(antiga)
    nova = criar_turma(nome="Turma Nova")
    cliente = entrar(aluno)
    assert "Entrar em outra turma" in cliente.get(reverse("contas:painel")).content.decode()
    cliente.post(reverse("contas:pedir_turma"), {"codigo": nova.codigo})
    painel = cliente.get(reverse("contas:painel")).content.decode()
    assert "Turma Antiga" in painel
    assert "Turma Nova" not in painel  # pendente (ADR 0020)
    assert "aguardando a aprovação do professor" in painel


def test_atividades_dizem_a_turma_de_quem_tem_mais_de_uma(entrar):
    um, outra = criar_turma(nome="Turma Um"), criar_turma(nome="Turma Dois")
    criar_atividade(um.professor, turmas=[um], tema="Tema da um")
    criar_atividade(outra.professor, turmas=[outra], tema="Tema da dois")
    aluno = criar_aluno(um)
    cliente = entrar(aluno)
    url = reverse("redacoes:minhas_atividades")
    assert "Turma: " not in cliente.get(url).content.decode()
    vincular(aluno, outra)
    html = cliente.get(url).content.decode()
    for esperado in ("Tema da um", "Tema da dois", "Turma: Turma Um", "Turma: Turma Dois"):
        assert esperado in html


def test_professor_nao_ve_as_outras_turmas_do_aluno(entrar):
    turma, alheia = criar_turma(), criar_turma(nome="Turma Alheia")
    aluno = criar_aluno(turma)
    vincular(aluno, alheia)
    cliente = entrar(turma.professor)
    for url in (reverse("contas:turma_detalhe", args=[turma.pk]), reverse("contas:painel")):
        assert "Turma Alheia" not in cliente.get(url).content.decode()


# ---------------------------------------------------------- administração
def test_admin_aprova_e_recusa_professores(entrar):
    admin = criar_administrador()
    aprovar, recusar = criar_professor(aprovado=False), criar_professor(aprovado=False)
    cliente = entrar(admin)
    lista = cliente.get(reverse("contas:professores_pendentes")).content.decode()
    assert aprovar.email in lista
    assert recusar.email in lista
    cliente.post(reverse("contas:professor_aprovar", args=[aprovar.pk]))
    cliente.post(reverse("contas:professor_recusar", args=[recusar.pk]))
    aprovar.refresh_from_db()
    recusar.refresh_from_db()
    assert aprovar.professor_aprovado_em is not None
    assert not recusar.is_active
    # Decidir de novo não muda nada e avisa.
    resposta = cliente.post(reverse("contas:professor_aprovar", args=[aprovar.pk]), follow=True)
    assert any("não está aguardando" in m for m in _mensagens(resposta))


def test_admin_busca_alunos_e_gerencia_turmas(entrar):
    admin = criar_administrador()
    antiga, nova = criar_turma(), criar_turma()
    aluno = criar_aluno(antiga, nome="Beatriz Lima")
    criar_aluno(nome="Carlos")
    cliente = entrar(admin)
    lista = cliente.get(reverse("contas:alunos"), {"q": "beatriz"}).content.decode()
    assert "Beatriz Lima" in lista
    assert "Carlos" not in lista
    url = reverse("contas:aluno_turmas", args=[aluno.pk])
    formulario = cliente.get(url).context["form"]
    assert list(formulario.fields["turma"].queryset) == [nova]
    resposta = cliente.post(url, {"turma": nova.pk})
    assert resposta["Location"] == url
    assert aluno.vinculos.get(turma=nova).pendente
    cliente.post(reverse("contas:aluno_sair_da_turma", args=[aluno.pk, antiga.pk]))
    assert [v.turma for v in aluno.vinculos.all()] == [nova]
    # Retirar de novo não muda nada e avisa.
    resposta = cliente.post(
        reverse("contas:aluno_sair_da_turma", args=[aluno.pk, antiga.pk]), follow=True
    )
    assert any("não está nesta turma" in m for m in _mensagens(resposta))


def test_admin_nao_inclui_na_mesma_turma(entrar, monkeypatch):
    from escriba.contas import servicos
    from escriba.contas.servicos import ErroDeRegra

    def falha(*args):
        raise ErroDeRegra("O aluno já está nesta turma.", codigo="aluno_ja_na_turma")

    monkeypatch.setattr(servicos, "incluir_aluno_na_turma", falha)
    aluno = criar_aluno(criar_turma())
    outra = criar_turma()
    cliente = entrar(criar_administrador())
    resposta = cliente.post(reverse("contas:aluno_turmas", args=[aluno.pk]), {"turma": outra.pk})
    assert resposta.status_code == 200
    assert "já está" in str(resposta.context["form"].errors["turma"])


# ------------------------------------------------------ exclusão de conta
def _reautenticar(client):
    """Confirma a senha pelo allauth, como pede a exclusão de conta (ADR 0017)."""
    resposta = client.post(reverse("account_reauthenticate"), {"password": SENHA})
    assert resposta.status_code == 302


def test_exclusao_exige_reautenticacao(entrar):
    cliente = entrar(criar_aluno())
    resposta = cliente.get(reverse("contas:excluir_conta"))
    assert resposta.status_code == 302
    assert resposta["Location"].startswith(reverse("account_reauthenticate"))


def test_aluno_exclui_a_propria_conta(client, entrar):
    aluno = criar_aluno(criar_turma())
    entrar(aluno)
    _reautenticar(client)
    assert client.get(reverse("contas:excluir_conta")).status_code == 200
    # Sem confirmar, nada acontece.
    assert client.post(reverse("contas:excluir_conta"), {}).status_code == 200
    resposta = client.post(reverse("contas:excluir_conta"), {"confirmo": "on"})
    assert resposta["Location"] == reverse("inicio")
    assert not Usuario.objects.filter(pk=aluno.pk).exists()
    assert client.get(reverse("contas:painel")).status_code == 302  # saiu


def test_professor_exclui_a_propria_conta_e_fica_anonimo(client, entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    entrar(professor)
    _reautenticar(client)
    resposta = client.post(reverse("contas:excluir_conta"), {"confirmo": "on"})
    assert resposta["Location"] == reverse("inicio")
    professor.refresh_from_db()
    turma.refresh_from_db()
    assert professor.nome == "Conta excluída"
    assert not professor.is_active
    assert turma.arquivada


def test_detalhe_da_turma_omite_matricula_vazia_e_separa_o_excluir(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    criar_aluno(turma, nome="Sem Matricula", matricula="")
    criar_aluno(turma, nome="Com Matricula", matricula="20261234")
    html = entrar(professor).get(reverse("contas:turma_detalhe", args=[turma.pk])).content.decode()
    assert "não informada" not in html
    assert "(matrícula 20261234)" in html
    assert html.index("Excluir turma") > html.index('id="titulo-alunos"')
    assert f'data-copiar="{turma.codigo}"' in html
