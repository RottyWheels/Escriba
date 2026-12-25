"""Eventos de auditoria de login e MFA (ADR 0017), ligados no ContasConfig.ready()."""

from allauth.account import signals as conta
from allauth.mfa import signals as mfa
from django.contrib.auth import get_user_model
from django.contrib.auth import signals as auth
from django.dispatch import receiver

from escriba.nucleo.servicos import TipoEvento, registrar_evento

from .models import normalizar_email
from .servicos import avisar_se_professor_pendente


@receiver(auth.user_logged_in, dispatch_uid="contas_auditar_login")
def auditar_login(sender, request, user, **kwargs):
    registrar_evento(TipoEvento.LOGIN, ator=user, alvo=user)


@receiver(auth.user_login_failed, dispatch_uid="contas_auditar_falha_de_login")
def auditar_falha_de_login(sender, credentials, request=None, **kwargs):
    """Guarda só o id da conta tentada, se ela existir; o email digitado não é gravado."""
    email = credentials.get("email") or credentials.get("username") or ""
    alvo = get_user_model().objects.filter(email=normalizar_email(email)).first()
    registrar_evento(TipoEvento.LOGIN_FALHOU, alvo=alvo)


@receiver(auth.user_logged_out, dispatch_uid="contas_marcar_saida")
def marcar_saida(sender, request, user, **kwargs):
    """Para a resposta mandar o navegador limpar o que guardou (ADR 0067)."""
    if request is not None:
        request.sessao_encerrada = True


@receiver(conta.email_confirmed, dispatch_uid="contas_avisar_professor_confirmado")
def avisar_professor_confirmado(sender, request, email_address, **kwargs):
    avisar_se_professor_pendente(email_address.user)


def _auditar_mfa(tipo):
    def receptor(sender, request=None, user=None, authenticator=None, **kwargs):
        registrar_evento(
            tipo,
            ator=user,
            alvo=user,
            dados={"autenticador_id": authenticator.pk if authenticator else None},
        )

    return receptor


_RECEPTORES_MFA = {
    mfa.authenticator_added: _auditar_mfa(TipoEvento.MFA_ATIVADO),
    mfa.authenticator_removed: _auditar_mfa(TipoEvento.MFA_DESATIVADO),
    mfa.authenticator_reset: _auditar_mfa(TipoEvento.MFA_CODIGOS_REGENERADOS),
    mfa.authentication_failed: _auditar_mfa(TipoEvento.MFA_FALHOU),
}
for _sinal, _receptor in _RECEPTORES_MFA.items():
    _sinal.connect(_receptor, dispatch_uid=f"contas_auditar_{id(_sinal)}")
