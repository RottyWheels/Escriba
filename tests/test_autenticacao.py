"""Cadastro, login e MFA obrigatório com o django-allauth (ADR 0017 e 0020)."""

import re

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa import signals as mfa
from allauth.mfa.adapter import get_adapter as adaptador_mfa
from allauth.mfa.models import Authenticator
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client
from django.urls import reverse

from escriba.nucleo.models import EventoAuditoria

from .fabricas import (
    SENHA,
    ativar_mfa,
    criar_administrador,
    criar_aluno,
    criar_professor,
    criar_turma,
)

pytestmark = pytest.mark.django_db
Usuario = get_user_model()


def _tipos():
    return list(EventoAuditoria.objects.order_by("id").values_list("tipo", flat=True))


# ---------------------------------------------------------------- cadastro
def _cadastro(**mudancas):
    dados = {
        "nome": "Ana Souza",
        "email": "Ana@Escola.edu.br",
        "perfil": "aluno",
        "matricula": " 2026 inf 01 ",
        "password1": SENHA,
        "password2": SENHA,
        "declara_idade": "on",
        "aceita_termos": "on",
    }
    dados.update(mudancas)
    return {chave: valor for chave, valor in dados.items() if valor is not None}


def test_cadastro_de_aluno(client):
    resposta = client.post(reverse("account_signup"), _cadastro())
    assert resposta.status_code == 302
    aluno = Usuario.objects.get()
    assert aluno.email == "ana@escola.edu.br"
    assert aluno.nome == "Ana Souza"
    assert aluno.perfil == "aluno"
    assert aluno.matricula == "2026INF01"
    assert aluno.aceitou_termos_em is not None
    assert aluno.versao_termos == "2026-12"
    assert not aluno.vinculos.exists()
    # Verificação de email obrigatória: chega um email e a conta ainda não entra.
    assert len(mail.outbox) == 1
    assert "ana@escola.edu.br" in mail.outbox[0].to


def test_cadastro_de_professor_fica_pendente(client):
    client.post(reverse("account_signup"), _cadastro(perfil="professor", declara_idade=None))
    professor = Usuario.objects.get()
    assert professor.perfil == "professor"
    assert professor.professor_pendente
    assert not professor.is_staff


@pytest.mark.parametrize(
    ("mudancas", "campo"),
    [
        ({"declara_idade": None}, "declara_idade"),
        ({"aceita_termos": None}, "aceita_termos"),
        ({"perfil": "administrador"}, "perfil"),
        ({"matricula": "   "}, "matricula"),
        ({"password1": "curta", "password2": "curta"}, "password1"),
    ],
)
def test_cadastro_invalido(client, mudancas, campo):
    resposta = client.post(reverse("account_signup"), _cadastro(**mudancas))
    assert resposta.status_code == 200
    assert campo in resposta.context["form"].errors
    assert not Usuario.objects.exists()


def _sem_o_email(resposta, email):
    return (
        resposta.redirect_chain,
        [str(m).replace(email, "X") for m in resposta.context["messages"]],
    )


@pytest.mark.parametrize("perfil", ["aluno", "professor"])
def test_cadastro_com_matricula_repetida_se_comporta_como_um_aceito(client, perfil):
    """Na tela do cadastro e no login com os mesmos dados (ADR 0068)."""
    criar_aluno(matricula="2026INF01")
    criar_administrador()
    casos = {
        "ana@escola.edu.br": (client, "2026INF01"),
        "outra@escola.edu.br": (Client(), "2026INF02"),
    }
    vistos = []
    for email, (cliente, matricula) in casos.items():
        dados = _cadastro(email=email, matricula=matricula, perfil=perfil)
        cadastrar = cliente.post(reverse("account_signup"), dados, follow=True)
        entrar = Client().post(
            reverse("account_login"), {"login": email, "password": SENHA}, follow=True
        )
        vistos.append((_sem_o_email(cadastrar, email), _sem_o_email(entrar, email)))
    assert vistos[0] == vistos[1]
    repetida = Usuario.objects.get(email="ana@escola.edu.br")
    assert repetida.matricula is None
    assert not EmailAddress.objects.get(user=repetida).verified
    (aviso,) = [m for m in mail.outbox if m.to == ["ana@escola.edu.br"]]
    assert aviso.subject == "[Escriba] Não foi possível criar a conta"
    assert "já está em uso" in aviso.body
    assert "2026INF01" not in aviso.body
    assert "confirm-email" not in aviso.body


def test_link_do_aviso_descarta_o_cadastro_e_libera_o_email(client):
    criar_aluno(matricula="2026INF01")
    client.post(reverse("account_signup"), _cadastro())
    (html, _tipo) = mail.outbox[0].alternatives[0]
    link = re.search(r"/cadastro/descartar/[^\"]+/", html).group()
    visitante = Client()
    assert "Apagar e criar de novo" in visitante.get(link).content.decode()
    assert Usuario.objects.filter(email="ana@escola.edu.br").exists()  # o GET não apaga
    assert visitante.post(link)["Location"] == reverse("account_signup")
    assert not Usuario.objects.filter(email="ana@escola.edu.br").exists()
    assert "não vale mais" in visitante.post(link).content.decode()


def test_link_de_descarte_nao_apaga_conta_de_verdade(client):
    from django.core import signing

    aluno = criar_aluno()
    token = signing.dumps(aluno.pk, salt="escriba.contas.descartar-cadastro")
    for tentativa in (token, "inventado"):
        client.post(reverse("contas:descartar_cadastro", args=[tentativa]))
    assert Usuario.objects.filter(pk=aluno.pk).exists()


def test_siape_repetido_nao_entra_na_fila_do_administrador(client, entrar):
    criar_professor(matricula="1234567")
    client.post(
        reverse("account_signup"),
        _cadastro(perfil="professor", matricula="1234567", declara_idade=None),
    )
    fila = entrar(criar_administrador()).get(reverse("contas:professores_pendentes"))
    assert not fila.context["professores"]


def test_tela_de_cadastro_mostra_termos(client):
    resposta = client.get(reverse("account_signup") + "?perfil=aluno")
    assert resposta.status_code == 200
    html = resposta.content.decode()
    assert reverse("contas:termos") in html
    assert "Tenho 12 anos ou mais" in html
    assert '<main id="conteudo"' in html


def test_termos_sao_publicos(client):
    resposta = client.get(reverse("contas:termos"))
    assert resposta.status_code == 200
    assert "12 anos" in resposta.content.decode()


# ------------------------------------------------------------------- login
def test_login_por_email_e_auditado(client):
    aluno = criar_aluno()
    resposta = client.post(
        reverse("account_login"), {"login": aluno.email.upper(), "password": SENHA}
    )
    assert resposta.status_code == 302
    assert resposta["Location"] == reverse("contas:painel")
    evento = EventoAuditoria.objects.get()
    assert (evento.tipo, evento.ator_id, evento.alvo_id) == ("login", aluno.pk, aluno.pk)


def test_sessao_dura_12_horas_e_nao_tem_lembrar_de_mim(client):
    aluno = criar_aluno()
    tela = client.get(reverse("account_login")).content.decode()
    assert "remember" not in tela
    # Mesmo mandando o campo, a sessão não vira a de duas semanas (ADR 0030).
    client.post(
        reverse("account_login"), {"login": aluno.email, "password": SENHA, "remember": "on"}
    )
    assert client.session.get_expiry_age() == 12 * 60 * 60
    assert client.session.get_expire_at_browser_close()


def test_falha_de_login_e_auditada_sem_o_email(client):
    aluno = criar_aluno()
    client.post(reverse("account_login"), {"login": aluno.email, "password": "errada"})
    client.post(reverse("account_login"), {"login": "ninguem@x.com", "password": "errada"})
    eventos = list(EventoAuditoria.objects.order_by("id").values("tipo", "alvo_id", "dados"))
    assert eventos == [
        {"tipo": "login_falhou", "alvo_id": aluno.pk, "dados": {}},
        {"tipo": "login_falhou", "alvo_id": None, "dados": {}},
    ]


def test_professor_recusado_nao_entra(client):
    professor = criar_professor(aprovado=False, is_active=False)
    resposta = client.post(reverse("account_login"), {"login": professor.email, "password": SENHA})
    assert resposta.status_code == 302
    assert resposta["Location"] == reverse("account_inactive")


def test_anonimo_vai_para_o_login(client):
    resposta = client.get(reverse("contas:painel"))
    assert resposta.status_code == 302
    assert resposta["Location"].startswith(reverse("account_login"))


# ------------------------------------------------------- MFA obrigatório
@pytest.mark.parametrize("fabrica", [criar_professor, criar_administrador])
def test_professor_e_admin_sem_mfa_vao_ativar(entrar, fabrica):
    cliente = entrar(fabrica(), com_mfa=False)
    resposta = cliente.get(reverse("contas:painel"))
    assert resposta.status_code == 302
    assert resposta["Location"] == reverse("mfa_activate_totp")
    # As telas do MFA, a reautenticação e a saída continuam abertas.
    assert cliente.get(reverse("mfa_index")).status_code == 200
    assert cliente.get(reverse("account_reauthenticate")).status_code == 200
    assert cliente.get(reverse("contas:termos")).status_code == 200


def test_professor_pendente_tambem_precisa_de_mfa(entrar):
    cliente = entrar(criar_professor(aprovado=False), com_mfa=False)
    assert cliente.get(reverse("contas:painel"))["Location"] == reverse("mfa_activate_totp")


@pytest.mark.parametrize("fabrica", [criar_professor, criar_administrador])
def test_com_mfa_ativo_passa(entrar, fabrica):
    assert entrar(fabrica()).get(reverse("contas:painel")).status_code == 200


def test_aluno_nao_precisa_de_mfa(entrar):
    assert entrar(criar_aluno()).get(reverse("contas:painel")).status_code == 200


def test_professor_nao_desliga_o_totp():
    adaptador = adaptador_mfa()
    assert not adaptador.can_delete_authenticator(ativar_mfa(criar_professor()))
    assert not adaptador.can_delete_authenticator(ativar_mfa(criar_administrador()))
    assert adaptador.can_delete_authenticator(ativar_mfa(criar_aluno()))
    codigos = Authenticator(user=criar_professor(), type=Authenticator.Type.RECOVERY_CODES)
    assert adaptador.can_delete_authenticator(codigos)


@pytest.mark.parametrize(
    ("sinal", "tipo"),
    [
        (mfa.authenticator_added, "mfa_ativado"),
        (mfa.authenticator_removed, "mfa_desativado"),
        (mfa.authenticator_reset, "mfa_codigos_regenerados"),
        (mfa.authentication_failed, "mfa_falhou"),
    ],
)
def test_eventos_do_mfa_sao_auditados(sinal, tipo):
    professor = criar_professor()
    autenticador = ativar_mfa(professor)
    sinal.send(sender=Authenticator, request=None, user=professor, authenticator=autenticador)
    evento = EventoAuditoria.objects.get()
    assert evento.tipo == tipo
    assert evento.ator_id == evento.alvo_id == professor.pk
    assert evento.dados == {"autenticador_id": autenticador.pk}


# ------------------------------------------------------------------ admin
@pytest.mark.parametrize("caminho", ["/admin/", "/admin/login/", "/admin/contas/usuario/"])
def test_admin_do_django_nao_existe(entrar, caminho):
    """Desligado no ADR 0048: nem o administrador com MFA chega lá."""
    assert entrar(criar_administrador()).get(caminho).status_code == 404


# ------------------------------------------------------------------ painel
def test_painel_por_perfil(entrar):
    assert "aguardando a aprovação do administrador" in (
        entrar(criar_professor(aprovado=False)).get(reverse("contas:painel")).content.decode()
    )
    criar_professor(aprovado=False)
    html = entrar(criar_administrador()).get(reverse("contas:painel")).content.decode()
    assert "2 itens esperam uma decisão sua." in html
    assert "Professores aguardando aprovação" in html


def test_codigos_de_recuperacao_sozinhos_nao_bastam(entrar):
    """Se o administrador remove o TOTP, sobram os códigos de recuperação; o
    professor ainda precisa ativar o TOTP de novo."""
    professor = criar_professor()
    Authenticator.objects.create(
        user=professor, type=Authenticator.Type.RECOVERY_CODES, data={"seed": "x"}
    )
    cliente = entrar(professor, com_mfa=False)
    assert cliente.get(reverse("contas:painel"))["Location"] == reverse("mfa_activate_totp")


def test_limite_de_tentativas_fica_no_cache_do_banco(client):
    """O allauth conta as tentativas no cache; com o cache no PostgreSQL, a contagem
    vale para todos os workers (ADR 0017)."""
    from django.conf import settings
    from django.db import connection

    assert settings.CACHES["default"]["BACKEND"].endswith("DatabaseCache")
    aluno = criar_aluno()
    client.post(reverse("account_login"), {"login": aluno.email, "password": "errada"})
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM nucleo_cache")
        assert cursor.fetchone()[0] > 0


def test_tela_de_cadastro_nao_mistura_ingles(client):
    """A frase do allauth com "sign in" é corrigida pelo catálogo do projeto (ADR 0025).

    Precisa do .mo compilado (`django-admin compilemessages`), como no CI e no compose."""
    pagina = client.get(reverse("account_signup") + "?perfil=aluno").content.decode()
    assert "sign in" not in pagina


@pytest.mark.parametrize("perfil", ["aluno", "professor"])
def test_campos_do_cadastro_sem_dois_pontos_e_sem_placeholder(client, perfil):
    resposta = client.get(reverse("account_signup") + f"?perfil={perfil}")
    form = resposta.context["form"]
    assert form.label_suffix == ""
    assert not any("placeholder" in campo.widget.attrs for campo in form.fields.values())
    pagina = resposta.content.decode()
    assert "placeholder=" not in pagina
    assert "Nome completo:" not in pagina


def test_regras_de_senha_resumidas_e_ligadas_ao_campo(client):
    pagina = client.get(reverse("account_signup") + "?perfil=aluno").content.decode()
    assert "Mínimo de 12 caracteres." in pagina
    assert 'aria-describedby="id_password1_helptext"' in pagina
    assert 'id="id_password1_helptext"' in pagina


# ------------------------------------------------- perfil antes do formulário
def test_cadastro_comeca_pela_escolha_do_perfil(client):
    pagina = client.get(reverse("account_signup")).content.decode()
    assert "?perfil=aluno" in pagina
    assert "?perfil=professor" in pagina
    assert 'name="password1"' not in pagina


@pytest.mark.parametrize(
    ("perfil", "rotulo", "pede_idade"),
    [("aluno", "Matrícula", True), ("professor", "SIAPE", False)],
)
def test_formulario_segue_o_perfil_escolhido(client, perfil, rotulo, pede_idade):
    form = client.get(reverse("account_signup") + f"?perfil={perfil}").context["form"]
    assert form["perfil"].is_hidden
    assert form["perfil"].value() == perfil
    assert form.fields["matricula"].label == rotulo
    assert ("declara_idade" in form.fields) is pede_idade


def test_perfil_invalido_na_url_volta_para_a_escolha(client):
    resposta = client.get(reverse("account_signup") + "?perfil=administrador")
    assert 'name="password1"' not in resposta.content.decode()


# ------------------------------------------------------- destino do login
@pytest.mark.parametrize(
    ("fabrica", "com_turma", "destino"),
    [
        (criar_aluno, True, "redacoes:minhas_atividades"),
        (criar_aluno, False, "contas:painel"),
        (criar_professor, False, "atividades:atividade_lista"),
    ],
)
def test_login_leva_as_atividades_do_perfil(client, fabrica, com_turma, destino):
    campos = {"turma": criar_turma()} if com_turma else {}
    usuario = fabrica(**campos)
    resposta = client.post(reverse("account_login"), {"login": usuario.email, "password": SENHA})
    assert resposta["Location"] == reverse(destino)


def test_email_de_confirmacao_tem_versao_html_com_o_template(client):
    client.post(reverse("account_signup"), _cadastro())
    (email,) = mail.outbox
    (html, tipo) = email.alternatives[0]
    assert tipo == "text/html"
    assert "Confirme seu email" in html
    assert "Confirmar email" in html
    assert "/static/img/email-simbolo.png" in html


def test_email_de_conta_ja_existente_tem_versao_html_com_o_template(client):
    aluno = criar_aluno()
    client.post(reverse("account_signup"), _cadastro(email=aluno.email))
    (email,) = mail.outbox
    (html, tipo) = email.alternatives[0]
    assert tipo == "text/html"
    assert "Conta já existente" in html
    assert "/static/img/email-simbolo.png" in html
    assert "/contas/password/reset/" in html


def test_email_de_conta_desconhecida_tem_versao_html_com_o_template(client):
    client.post(reverse("account_reset_password"), {"email": "ninguem@escola.edu.br"})
    (email,) = mail.outbox
    (html, tipo) = email.alternatives[0]
    assert tipo == "text/html"
    assert "Não encontramos sua conta" in html
    assert "/contas/signup/" in html
