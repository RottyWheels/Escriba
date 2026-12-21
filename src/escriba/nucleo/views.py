"""Views públicas do núcleo: página inicial e healthcheck.

Toda view do sistema exige login (LoginRequiredMiddleware); as públicas
declaram isso com @login_not_required, e o teste de políticas confere (ADR 0016).
"""

from django.contrib.auth.decorators import login_not_required
from django.db import connection
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import servicos
from .servicos import avisos_do_usuario


@login_not_required
@require_GET
def inicio(request: HttpRequest) -> HttpResponse:
    return render(request, "nucleo/inicio.html")


@login_not_required
@never_cache
@require_GET
def healthz(request: HttpRequest) -> JsonResponse:
    """Responde 200 se a aplicação e o banco estão de pé (ADR 0019)."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return JsonResponse({"status": "erro", "banco": "indisponível"}, status=503)
    return JsonResponse({"status": "ok"})


# ------------------------------------------------------------------ avisos
# Funções simples: nucleo é a camada de baixo e não usa o PoliticaMixin de contas.
# A política (quem tem conta) é a do LoginRequiredMiddleware; cada pessoa só mexe nos
# próprios avisos, porque os serviços sempre filtram pelo usuário da requisição.
@require_GET
def avisos(request: HttpRequest) -> HttpResponse:
    return render(request, "nucleo/avisos.html", {"avisos": avisos_do_usuario(request.user)})


avisos.politica_autorizacao = "quem tem conta (só os próprios avisos)"


@require_POST
def marcar_aviso_lido(request: HttpRequest, pk: int) -> HttpResponse:
    if not servicos.marcar_aviso_lido(request.user, pk):
        raise Http404
    return redirect("nucleo:avisos")


marcar_aviso_lido.politica_autorizacao = "quem tem conta (só os próprios avisos)"


@require_POST
def marcar_avisos_lidos(request: HttpRequest) -> HttpResponse:
    servicos.marcar_avisos_lidos(request.user)
    return redirect("nucleo:avisos")


marcar_avisos_lidos.politica_autorizacao = "quem tem conta (só os próprios avisos)"
