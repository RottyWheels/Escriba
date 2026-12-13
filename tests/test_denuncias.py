"""Canal de denúncia e contato (ADR 0020, RF36): serviços, restrições e telas."""

import pytest
from django.core import mail
from django.db import IntegrityError, transaction
from django.urls import reverse

from escriba.correcao import servicos as correcao
from escriba.denuncias import servicos
from escriba.denuncias.models import Denuncia
from escriba.nucleo.models import EventoAuditoria

from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_professor,
    criar_redacao_vencida,
    criar_turma,
    tipo,
)
from .regras import erro_de_regra

pytestmark = pytest.mark.django_db

ANONIMO = {"nome": "Maria Responsável", "email": "maria@exemplo.com"}


def _corrigida(comentario="Reveja a conclusão."):
    """Redação de texto com a correção concluída, com um marcador comentado."""
    redacao = criar_redacao_vencida()
    professor = redacao.turma.professor
    texto = redacao.texto
    correcao.marcar_trecho(
        professor, redacao, tipo=tipo(), inicio=0, fim=len(texto.split()[0]), comentario="Que feio."
    )
    correcao.salvar_notas(
        professor,
        redacao,
        notas=dict.fromkeys(correcao.COMPETENCIAS, 120),
        comentario=comentario,
    )
    correcao.concluir(professor, redacao)
    return redacao


# ------------------------------------------------------------------ serviços
def test_quem_tem_conta_denuncia_identificado_pela_conta():
    aluno = criar_aluno()
    denuncia = servicos.registrar(
        aluno, tipo="violacao", texto="  Comentário ofensivo.  ", **ANONIMO
    )
    assert denuncia.autor == aluno
    assert (denuncia.nome, denuncia.email) == ("", "")
    assert denuncia.texto == "Comentário ofensivo."
    assert denuncia.status == "aberta"
    assert len(denuncia.protocolo) == 10
    evento = EventoAuditoria.objects.get(tipo="denuncia_registrada")
    assert (evento.ator_id, evento.alvo_id, evento.dados) == (aluno.pk, denuncia.pk, {})


def test_sem_conta_exige_nome_e_email():
    with erro_de_regra("sem_contato"):
        servicos.registrar(None, tipo="exclusao_da_conta", texto="Quero apagar a conta.")
    denuncia = servicos.registrar(None, tipo="exclusao_da_conta", texto="Apagar.", **ANONIMO)
    assert denuncia.autor is None
    assert denuncia.email_de_contato == "maria@exemplo.com"
    assert EventoAuditoria.objects.get(tipo="denuncia_registrada").ator_id is None


@pytest.mark.parametrize(
    ("campos", "codigo"),
    [
        ({"tipo": "spam", "texto": "Oi."}, "tipo_invalido"),
        ({"tipo": "outro", "texto": "   "}, "relato_vazio"),
        ({"tipo": "outro", "texto": "x" * 5001}, "texto_longo"),
    ],
)
def test_denuncia_invalida(campos, codigo):
    with erro_de_regra(codigo):
        servicos.registrar(criar_aluno(), **campos)
    assert not Denuncia.objects.exists()


def test_aluno_denuncia_a_propria_correcao_com_copia_dos_comentarios():
    redacao = _corrigida()
    alvo = servicos.alvo_da_correcao(redacao.aluno, redacao.pk)
    assert alvo.tipo == "correcao.correcao"
    assert alvo.id == redacao.correcao.pk
    assert alvo.conteudo == "Comentário geral: Reveja a conclusão.\n1 ORT: Que feio."
    denuncia = servicos.registrar(redacao.aluno, tipo="violacao", texto="Ofensa.", alvo=alvo)
    assert (denuncia.alvo_tipo, denuncia.alvo_id) == ("correcao.correcao", alvo.id)
    assert "Que feio." in denuncia.conteudo


def test_so_denuncia_a_correcao_que_ve():
    redacao = _corrigida()
    assert servicos.alvo_da_correcao(criar_aluno(redacao.turma), redacao.pk) is None
    rascunho = criar_redacao_vencida()
    correcao.salvar_notas(rascunho.turma.professor, rascunho, notas={})
    assert servicos.alvo_da_correcao(rascunho.aluno, rascunho.pk) is None


def test_sem_conta_nao_denuncia_conteudo():
    redacao = _corrigida()
    alvo = servicos.alvo_da_correcao(redacao.aluno, redacao.pk)
    with erro_de_regra("alvo_sem_conta"):
        servicos.registrar(None, tipo="violacao", texto="Ofensa.", alvo=alvo, **ANONIMO)


def test_administrador_responde_e_a_resposta_vai_por_email(django_capture_on_commit_callbacks):
    admin = criar_administrador()
    aluno = criar_aluno()
    denuncia = servicos.registrar(aluno, tipo="acesso_aos_dados", texto="Quero meus dados.")
    servicos.analisar(admin, denuncia)
    with django_capture_on_commit_callbacks(execute=True):
        respondida = servicos.responder(admin, denuncia, "  Enviamos seus dados.  ")
    assert respondida.status == "respondida"
    assert respondida.resposta == "Enviamos seus dados."
    assert respondida.respondida_por == admin
    assert respondida.respondida_em is not None
    evento = EventoAuditoria.objects.get(tipo="denuncia_respondida")
    assert (evento.ator_id, evento.alvo_id) == (admin.pk, denuncia.pk)
    (email,) = mail.outbox
    assert email.to == [aluno.email]
    assert denuncia.protocolo in email.subject
    assert "Enviamos seus dados." in email.body
    with erro_de_regra("denuncia_respondida"):
        servicos.responder(admin, denuncia, "De novo.")
    with erro_de_regra("denuncia_respondida"):
        servicos.analisar(admin, denuncia)


def test_resposta_a_quem_nao_tem_conta_vai_para_o_email_informado(
    django_capture_on_commit_callbacks,
):
    denuncia = servicos.registrar(None, tipo="outro", texto="Dúvida.", **ANONIMO)
    with django_capture_on_commit_callbacks(execute=True):
        servicos.responder(criar_administrador(), denuncia, "Respondido.")
    assert mail.outbox[0].to == ["maria@exemplo.com"]


def test_conta_excluida_deixa_a_denuncia_sem_autor_e_sem_email(
    django_capture_on_commit_callbacks,
):
    aluno = criar_aluno()
    denuncia = servicos.registrar(aluno, tipo="outro", texto="Dúvida.")
    aluno.delete()
    denuncia.refresh_from_db()
    assert denuncia.autor is None
    with django_capture_on_commit_callbacks(execute=True):
        servicos.responder(criar_administrador(), denuncia, "Respondido.")
    assert mail.outbox == []


@pytest.mark.parametrize("usuario", [criar_professor, criar_aluno])
def test_so_o_administrador_trata(usuario):
    denuncia = servicos.registrar(None, tipo="outro", texto="Dúvida.", **ANONIMO)
    with erro_de_regra("sem_permissao"):
        servicos.responder(usuario(), denuncia, "Oi.")
    with erro_de_regra("resposta_vazia"):
        servicos.responder(criar_administrador(), denuncia, "  ")


# ------------------------------------------------------------- restrições
@pytest.mark.parametrize(
    "campos",
    [
        {"status": "respondida"},  # respondida sem resposta
        {"nome": "Fulano"},  # com conta e nome digitado
        {"alvo_id": 1},  # alvo sem tipo
        {"texto": ""},
        {"tipo": "spam"},
    ],
)
def test_restricoes_do_banco(campos):
    dados = {"tipo": "outro", "texto": "Oi.", "autor": criar_aluno(), **campos}
    with pytest.raises(IntegrityError), transaction.atomic():
        Denuncia.objects.create(**dados)


# ----------------------------------------------------------------- telas
def test_formulario_publico_registra_e_mostra_o_protocolo(client):
    resposta = client.get(reverse("denuncias:nova"))
    assert 'name="nome"' in resposta.text
    resposta = client.post(
        reverse("denuncias:nova"),
        {"tipo": "exclusao_da_conta", "texto": "Apaguem a conta do meu filho.", **ANONIMO},
        follow=True,
    )
    denuncia = Denuncia.objects.get()
    assert denuncia.nome == "Maria Responsável"
    assert denuncia.protocolo in resposta.text


def test_formulario_publico_exige_contato(client):
    resposta = client.post(reverse("denuncias:nova"), {"tipo": "outro", "texto": "Oi."})
    assert resposta.status_code == 200
    assert resposta.context["form"].has_error("email", code="required")
    assert not Denuncia.objects.exists()


def test_quem_tem_conta_nao_preenche_contato_e_vai_para_a_denuncia(entrar):
    aluno = criar_aluno()
    cliente = entrar(aluno)
    assert 'name="nome"' not in cliente.get(reverse("denuncias:nova")).text
    resposta = cliente.post(reverse("denuncias:nova"), {"tipo": "outro", "texto": "Dúvida."})
    denuncia = Denuncia.objects.get()
    assert resposta["Location"] == reverse("denuncias:detalhe", args=[denuncia.pk])
    assert denuncia.autor == aluno


def test_armadilha_para_robos_nao_grava(client):
    resposta = client.post(
        reverse("denuncias:nova"),
        {"tipo": "outro", "texto": "Compre já!", "site": "http://spam", **ANONIMO},
    )
    assert resposta.status_code == 302
    assert not Denuncia.objects.exists()


def test_limite_de_envios_por_ip(client):
    dados = {"tipo": "outro", "texto": "Oi.", **ANONIMO}
    for _vez in range(5):
        client.post(reverse("denuncias:nova"), dados)
    resposta = client.post(reverse("denuncias:nova"), dados, follow=True)
    assert Denuncia.objects.count() == 5
    assert "Muitos envios seguidos" in resposta.text


def test_aluno_denuncia_a_correcao_pelo_resultado(entrar):
    redacao = _corrigida()
    cliente = entrar(redacao.aluno)
    resultado = cliente.get(reverse("correcao:resultado", args=[redacao.pk]))
    url = f"{reverse('denuncias:nova')}?redacao={redacao.pk}"
    assert url in resultado.text
    assert "Que feio." in cliente.get(url).text
    cliente.post(url, {"tipo": "violacao", "texto": "Comentário ofensivo."})
    denuncia = Denuncia.objects.get()
    assert denuncia.alvo_id == redacao.correcao.pk


def test_professor_nao_ve_o_botao_de_denunciar(entrar):
    redacao = _corrigida()
    cliente = entrar(redacao.turma.professor)
    assert "?redacao=" not in cliente.get(reverse("correcao:resultado", args=[redacao.pk])).text


@pytest.mark.parametrize("quem", ["anonimo", "colega"])
def test_correcao_que_nao_ve_da_404(client, entrar, quem):
    redacao = _corrigida()
    if quem == "colega":
        client = entrar(criar_aluno(redacao.turma))
    url = f"{reverse('denuncias:nova')}?redacao={redacao.pk}"
    assert client.get(url).status_code == 404


def test_minhas_denuncias_mostra_so_as_proprias(entrar):
    aluno = criar_aluno()
    minha = servicos.registrar(aluno, tipo="outro", texto="Minha.")
    outra = servicos.registrar(criar_aluno(), tipo="outro", texto="Outra.")
    texto = entrar(aluno).get(reverse("denuncias:minhas")).text
    assert minha.protocolo in texto
    assert outra.protocolo not in texto


def test_administrador_filtra_e_responde_pela_tela(entrar, django_capture_on_commit_callbacks):
    admin = criar_administrador()
    aberta = servicos.registrar(None, tipo="outro", texto="Aberta.", **ANONIMO)
    respondida = servicos.registrar(None, tipo="outro", texto="Velha.", **ANONIMO)
    servicos.responder(admin, respondida, "Ok.")
    cliente = entrar(admin)
    texto = cliente.get(reverse("denuncias:fila"), {"status": "aberta"}).text
    assert aberta.protocolo in texto
    assert respondida.protocolo not in texto
    detalhe = cliente.get(reverse("denuncias:detalhe", args=[aberta.pk])).text
    assert "maria@exemplo.com" in detalhe
    url = reverse("denuncias:tratar", args=[aberta.pk])
    cliente.post(url, {"acao": "analisar"})
    aberta.refresh_from_db()
    assert aberta.status == "em_analise"
    cliente.post(url, {"acao": "responder", "resposta": ""})
    aberta.refresh_from_db()
    assert aberta.status == "em_analise"
    with django_capture_on_commit_callbacks(execute=True):
        cliente.post(url, {"acao": "responder", "resposta": "Resolvido."})
    aberta.refresh_from_db()
    assert aberta.resposta == "Resolvido."
    assert len(mail.outbox) == 1
    resposta = cliente.post(url, {"acao": "analisar"}, follow=True)
    assert "já foi respondida" in resposta.text


def test_autor_ve_a_resposta_sem_o_formulario(entrar):
    aluno = criar_aluno(criar_turma())
    denuncia = servicos.registrar(aluno, tipo="outro", texto="Dúvida.")
    servicos.responder(criar_administrador(), denuncia, "Resposta clara.")
    texto = entrar(aluno).get(reverse("denuncias:detalhe", args=[denuncia.pk])).text
    assert "Resposta clara." in texto
    assert 'name="resposta"' not in texto


@pytest.mark.parametrize(
    "rota", ["contas:termos", "contas:privacidade", "contas:seguranca_e_riscos"]
)
def test_paginas_publicas_marcadas_como_rascunho_e_com_os_links(client, rota):
    texto = client.get(reverse(rota)).text
    assert "Rascunho para revisão" in texto
    for outra in ("contas:privacidade", "contas:seguranca_e_riscos", "denuncias:nova"):
        assert reverse(outra) in texto
