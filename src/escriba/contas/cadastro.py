"""Cadastro em dois passos: primeiro o perfil, depois o formulário (RF01)."""

from allauth.account.views import SignupView
from django.shortcuts import render

from .models import Perfil

PERFIS_DO_CADASTRO = (Perfil.ALUNO, Perfil.PROFESSOR)


class CadastroView(SignupView):
    """O cadastro do allauth, com a escolha do perfil antes do formulário.

    As proteções do allauth (limite de tentativas, redirecionar quem já entrou) vêm da
    classe de base.
    """

    def _perfil(self) -> str | None:
        origem = self.request.POST if self.request.method == "POST" else self.request.GET
        perfil = origem.get("perfil")
        return perfil if perfil in PERFIS_DO_CADASTRO else None

    def get(self, request, *args, **kwargs):
        if self._perfil() is None:
            return render(request, "contas/escolher_perfil.html")
        return super().get(request, *args, **kwargs)

    def get_initial(self):
        return {**super().get_initial(), "perfil": self._perfil()}

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "perfil_escolhido": self._perfil()}


cadastro = CadastroView.as_view()
