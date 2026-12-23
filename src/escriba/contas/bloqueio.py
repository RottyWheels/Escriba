"""Conta suspensa ou encerrada não usa o sistema (ADR 0061).

A sanção pode começar depois de registrada, então a conferência é a cada pedido de
quem está logado: a sessão é encerrada na primeira visita depois do início. O canal
de denúncia e contato continua aberto, sem login, para recorrer e pedir os dados.
"""

from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.utils import formats, timezone
from django.utils.translation import gettext as _

from . import servicos


def mensagem_de_bloqueio(bloqueio) -> str:
    if bloqueio.fim is None:
        return _(
            "Sua conta foi encerrada por uso abusivo do canal de denúncia. O canal de "
            "denúncia e contato continua aberto para recorrer e pedir seus dados."
        )
    return _(
        "Sua conta está suspensa até %(fim)s por uso abusivo do canal de denúncia. O canal "
        "de denúncia e contato continua aberto para recorrer e pedir seus dados."
    ) % {"fim": formats.date_format(timezone.localtime(bloqueio.fim), "d/m/Y H:i")}


class BloqueioMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not request.user.is_authenticated:
            return None
        bloqueio = servicos.bloqueio_vigente(request.user)
        if bloqueio is None:
            return None
        logout(request)
        messages.error(request, mensagem_de_bloqueio(bloqueio))
        # De novo no mesmo endereço, já sem conta: o público abre, o resto pede login.
        return redirect(request.get_full_path())
