"""Teto do tamanho de uma requisição (ADR 0060).

O Django não limita o corpo com arquivos: sem isto, um envio de centenas de MB seria
gravado em disco antes de o serviço recusar pelo tamanho.
"""

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string


class LimiteDaRequisicaoMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            tamanho = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            tamanho = 0  # o Django também lê o corpo como vazio
        if tamanho > settings.LIMITE_DA_REQUISICAO:
            # Sem request no template: sessão e usuário ainda não existem aqui.
            return HttpResponse(render_to_string("413.html"), status=413)
        return self.get_response(request)


class PaginasSemCacheMiddleware:
    """O navegador não guarda as páginas do sistema (ADR 0067): depois de sair, o botão
    Voltar pede a página de novo, em vez de mostrar a redação e as notas. Quando a
    sessão se encerra, o navegador também apaga o que as telas guardaram nele. Os
    arquivos estáticos saem antes daqui, pelo WhiteNoise, e continuam em cache."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resposta = self.get_response(request)
        if not resposta.has_header("Cache-Control"):
            resposta["Cache-Control"] = "private, no-store"
        if getattr(request, "sessao_encerrada", False):
            resposta["Clear-Site-Data"] = '"storage"'
        return resposta
