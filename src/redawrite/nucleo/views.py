"""Views públicas do núcleo: página inicial e healthcheck.

Toda view do sistema exige login (LoginRequiredMiddleware); as públicas
declaram isso com @login_not_required, e o teste de políticas confere (ADR 0016).
"""

from django.contrib.auth.decorators import login_not_required
from django.db import connection
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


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
