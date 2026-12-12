"""Views do módulo contas. A regra fica em `politicas` e `servicos`; aqui só HTTP."""

from django.contrib.auth.decorators import login_not_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView

from . import politicas
from .mixins import PoliticaMixin
from .models import Turma, Usuario
from .servicos import VERSAO_TERMOS


@login_not_required
@require_GET
def termos(request: HttpRequest) -> HttpResponse:
    """Termos de uso e política de privacidade, públicos (ADR 0020)."""
    return render(request, "contas/termos.html", {"versao": VERSAO_TERMOS})


class PainelView(PoliticaMixin, TemplateView):
    """Página inicial de quem entrou; o conteúdo depende do perfil."""

    template_name = "contas/painel.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        user = self.request.user
        if politicas.e_professor_aprovado(user):
            contexto["turmas"] = Turma.objects.visiveis_para(user).ativas()
            contexto["pedidos_pendentes"] = (
                Usuario.objects.visiveis_para(user)
                .filter(turma__professor=user, turma_aprovada_em__isnull=True)
                .count()
            )
        elif politicas.e_administrador(user):
            contexto["professores_pendentes"] = Usuario.objects.filter(
                perfil="professor", is_active=True, professor_aprovado_em__isnull=True
            ).count()
        elif politicas.e_aluno(user):
            # A turma só aparece depois de aprovada (ADR 0020).
            contexto["turma"] = Turma.objects.visiveis_para(user).first()
        return contexto
