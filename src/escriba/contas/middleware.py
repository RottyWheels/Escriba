"""MFA obrigatório para professor e administrador (ADR 0017).

O allauth oferece o MFA mas não obriga. Este middleware manda o professor ou o
administrador sem TOTP ativo para a tela de ativação, e só libera o que for
preciso para ativar: as telas do MFA, a reautenticação e a saída.
"""

from allauth.mfa.models import Authenticator
from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django.utils.translation import gettext as _

from .models import Perfil

PERFIS_COM_MFA = (Perfil.PROFESSOR, Perfil.ADMINISTRADOR)
ROTAS_LIVRES = {
    "account_logout",
    "account_reauthenticate",
    "healthz",
    "inicio",
    "contas:termos",
    "nucleo:tema",
}


class MFAObrigatorioMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        # Desligável só no ambiente de teste da Vercel (settings/vercel.py).
        if not getattr(settings, "MFA_OBRIGATORIO", True):
            return None
        user = request.user
        if not user.is_authenticated or user.perfil not in PERFIS_COM_MFA:
            return None
        rota = request.resolver_match.view_name if request.resolver_match else ""
        if rota in ROTAS_LIVRES or rota.startswith("mfa_"):
            return None
        # Só o TOTP conta: códigos de recuperação sozinhos (sobra de um TOTP removido
        # pelo administrador) não bastam.
        if is_mfa_enabled(user, types=[Authenticator.Type.TOTP]):
            return None
        messages.warning(
            request,
            _(
                "Professores e administradores precisam ativar a verificação em duas etapas "
                "antes de continuar."
            ),
        )
        return redirect("mfa_activate_totp")
