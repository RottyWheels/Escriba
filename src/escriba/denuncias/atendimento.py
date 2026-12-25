"""Telas do atendimento aos pedidos de acesso e de exclusão de dados (RF36, LGPD).

Só o administrador, depois de reautenticar. A busca vai por POST, para o email não
ficar no endereço nem no log de acesso.
"""

from allauth.account.decorators import reauthentication_required
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import FormView

from escriba.contas import servicos as contas
from escriba.contas.servicos import ErroDeRegra, PoliticaMixin

from . import politicas, servicos
from .formularios import (
    FormularioDeBuscaDeConta,
    FormularioDeCorrecaoDeDados,
    FormularioDeExclusaoAPedido,
)

# A reautenticação vai em `get` e `post`, para a política (403) ser checada antes.
REAUTENTICADO = [
    method_decorator(reauthentication_required, name=metodo) for metodo in ("get", "post")
]


def _reautenticado(classe):
    for decorador in REAUTENTICADO:
        classe = decorador(classe)
    return classe


class _AtendimentoMixin(PoliticaMixin):
    politica_autorizacao = "administrador, depois de reautenticar"

    def tem_permissao(self) -> bool:
        return politicas.pode_tratar(self.request.user)


class _ContaMixin(_AtendimentoMixin):
    """A conta atendida; administrador ou conta que não existe dão 404."""

    @cached_property
    def conta(self):
        conta = contas.conta_para_atendimento(self.request.user, self.kwargs["pk"])
        if conta is None:
            raise Http404
        return conta

    def checar_objeto(self) -> None:
        self.conta  # noqa: B018


@_reautenticado
class BuscaDeContaView(_AtendimentoMixin, FormView):
    template_name = "denuncias/atendimento_busca.html"
    form_class = FormularioDeBuscaDeConta

    def form_valid(self, form):
        conta = contas.buscar_conta(self.request.user, form.cleaned_data["termo"])
        if conta is None:
            messages.error(self.request, _("Nenhuma conta de aluno ou professor com esses dados."))
            return redirect("denuncias:dados_busca")
        return redirect("denuncias:dados_conta", conta.pk)


@_reautenticado
class ContaAtendidaView(_ContaMixin, FormView):
    """Os dados de uma conta (GET) e a exclusão dela (POST)."""

    template_name = "denuncias/atendimento_conta.html"
    form_class = FormularioDeExclusaoAPedido
    success_url = reverse_lazy("denuncias:fila")

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "conta": self.conta}

    def get_context_data(self, **kwargs):
        contas.registrar_consulta_de_conta(self.request.user, self.conta)
        return {**super().get_context_data(**kwargs), "conta": self.conta}

    def form_valid(self, form):
        try:
            servicos.excluir_conta_a_pedido(self.request.user, self.conta)
        except ErroDeRegra as erro:
            messages.error(self.request, erro.mensagem)
            return redirect("denuncias:dados_conta", self.conta.pk)
        messages.success(
            self.request, _("Conta excluída. Responda ao pedido na fila de denúncias.")
        )
        return super().form_valid(form)


@_reautenticado
class CorrigirDadosView(_ContaMixin, FormView):
    """Corrige o nome e a matrícula da conta, a pedido da pessoa (LGPD, ADR 0030)."""

    template_name = "denuncias/atendimento_corrigir.html"
    form_class = FormularioDeCorrecaoDeDados

    def get_initial(self):
        return {"nome": self.conta.nome, "matricula": self.conta.matricula}

    def get_context_data(self, **kwargs):
        contas.registrar_consulta_de_conta(self.request.user, self.conta)
        return {**super().get_context_data(**kwargs), "conta": self.conta}

    def form_valid(self, form):
        try:
            mudou = contas.corrigir_dados_da_conta(
                self.request.user,
                self.conta,
                nome=form.cleaned_data["nome"],
                matricula=form.cleaned_data["matricula"],
            )
        except ErroDeRegra as erro:
            form.add_error(None, erro.mensagem)
            return self.form_invalid(form)
        messages.success(
            self.request,
            _("Dados corrigidos.") if mudou else _("Nada mudou: os dados já eram esses."),
        )
        return redirect("denuncias:dados_conta", self.conta.pk)


@method_decorator(reauthentication_required, name="post")
class ExportarDadosView(_ContaMixin, View):
    """O ZIP com os dados da conta. Só POST: cada download fica na auditoria."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        resposta = HttpResponse(
            servicos.exportar_dados(request.user, self.conta), content_type="application/zip"
        )
        nome = f"dados-da-conta-{self.conta.pk}.zip"
        resposta["Content-Disposition"] = f'attachment; filename="{nome}"'
        resposta["Cache-Control"] = "private, no-store"
        return resposta
