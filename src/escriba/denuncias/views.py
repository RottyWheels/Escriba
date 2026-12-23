"""Telas do canal de denúncia e contato (ADR 0020, RF36).

O formulário é público: um responsável sem conta também denuncia. Quem tem conta
acompanha as próprias denúncias; o administrador trata a fila e responde.
"""

from allauth.core import ratelimit
from django import forms
from django.contrib import messages
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import DetailView, FormView, ListView

from escriba.contas.servicos import ErroDeRegra, PoliticaMixin

from . import abuso, politicas, servicos
from .formularios import (
    FiltroDaFila,
    FormularioDeCaso,
    FormularioDeDecisao,
    FormularioDeDenuncia,
    FormularioDeResposta,
)
from .models import CasoDeAbuso, Denuncia, Sancao, Status


class NovaDenunciaView(FormView):
    """Pública (login_not_required no urls.py). Com ?redacao=<id>, quem tem conta
    denuncia a correção daquela redação, se a vê."""

    template_name = "denuncias/nova.html"
    form_class = FormularioDeDenuncia

    def dispatch(self, request, *args, **kwargs):
        self.alvo = None
        redacao = request.GET.get("redacao", "")
        if redacao:
            if not request.user.is_authenticated or not redacao.isdigit():
                raise Http404
            self.alvo = servicos.alvo_da_correcao(request.user, int(redacao))
            if self.alvo is None:
                raise Http404
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "com_conta": self.request.user.is_authenticated}

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "alvo": self.alvo}

    def post(self, request, *args, **kwargs):
        # Limite por IP (ACCOUNT_RATE_LIMITS["denuncia"]), com o cache do allauth.
        if not ratelimit.consume(request, action="denuncia"):
            messages.error(request, _("Muitos envios seguidos. Tente de novo mais tarde."))
            return redirect(request.get_full_path())
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        dados = form.cleaned_data
        if form.e_robo:
            # Não conta ao robô que foi barrado.
            messages.success(self.request, _("Denúncia registrada."))
            return redirect("denuncias:nova")
        user = self.request.user
        try:
            denuncia = servicos.registrar(
                user if user.is_authenticated else None,
                tipo=dados["tipo"],
                texto=dados["texto"],
                nome=dados.get("nome", ""),
                email=dados.get("email", ""),
                alvo=self.alvo,
                protocolo_do_caso=dados.get("protocolo_do_caso", ""),
            )
        except ErroDeRegra as erro:
            form.add_error(None, forms.ValidationError(erro.mensagem, code=erro.codigo))
            return self.form_invalid(form)
        messages.success(
            self.request,
            _("Denúncia registrada com o protocolo %(protocolo)s.")
            % {"protocolo": denuncia.protocolo},
        )
        if user.is_authenticated:
            return redirect("denuncias:detalhe", denuncia.pk)
        messages.info(self.request, _("A resposta vai para o email que você informou."))
        return redirect("denuncias:nova")


class MinhasDenunciasView(PoliticaMixin, ListView):
    politica_autorizacao = "quem tem conta, exceto o administrador (as próprias denúncias)"
    template_name = "denuncias/minhas.html"
    context_object_name = "denuncias"

    def tem_permissao(self) -> bool:
        return politicas.pode_ver_as_proprias(self.request.user)

    def get_queryset(self):
        return Denuncia.objects.visiveis_para(self.request.user).filter(autor=self.request.user)


class DenunciaDetalheView(PoliticaMixin, DetailView):
    politica_autorizacao = "autor da denúncia ou administrador (escopo visiveis_para)"
    template_name = "denuncias/detalhe.html"
    context_object_name = "denuncia"

    def get_queryset(self):
        return Denuncia.objects.visiveis_para(self.request.user).select_related("autor")

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["pode_tratar"] = politicas.pode_tratar(self.request.user)
        if contexto["pode_tratar"]:
            contexto["caso"] = CasoDeAbuso.objects.filter(denuncia=self.object).first()
            contexto["pode_abrir_caso"] = not abuso.motivo_para_nao_abrir(self.object)
            contexto["recurso_de"] = abuso.recurso_pendente_de(self.object)
            if self.object.status != Status.RESPONDIDA and not contexto["recurso_de"]:
                contexto["form"] = FormularioDeResposta()
        return contexto


class FilaView(PoliticaMixin, ListView):
    politica_autorizacao = "administrador"
    template_name = "denuncias/fila.html"
    context_object_name = "denuncias"
    paginate_by = 50

    def tem_permissao(self) -> bool:
        return politicas.pode_tratar(self.request.user)

    def get_queryset(self):
        self.filtro = FiltroDaFila(self.request.GET or None)
        denuncias = Denuncia.objects.visiveis_para(self.request.user).select_related("autor")
        if self.filtro.is_valid() and self.filtro.cleaned_data["status"]:
            denuncias = denuncias.filter(status=self.filtro.cleaned_data["status"])
        # Pelo prazo (ADR 0026): primeiro as que esperam resposta, da mais antiga (prazo
        # mais perto) para a mais nova; depois as respondidas, da mais recente.
        return denuncias.order_by(F("respondida_em").desc(nulls_first=True), "criado_em", "id")

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "filtro": self.filtro}


class TratarDenunciaView(PoliticaMixin, View):
    """Marca como em análise ou responde. Só POST."""

    politica_autorizacao = "administrador"
    http_method_names = ["post"]

    def tem_permissao(self) -> bool:
        return politicas.pode_tratar(self.request.user)

    def post(self, request, *args, **kwargs):
        denuncia = get_object_or_404(Denuncia.objects.visiveis_para(request.user), pk=kwargs["pk"])
        try:
            if request.POST.get("acao") == "analisar":
                servicos.analisar(request.user, denuncia)
                messages.success(request, _("Denúncia marcada como em análise."))
            else:
                form = FormularioDeResposta(request.POST)
                if not form.is_valid():
                    for erros in form.errors.values():
                        messages.error(request, erros[0])
                    return redirect("denuncias:detalhe", denuncia.pk)
                servicos.responder(request.user, denuncia, form.cleaned_data["resposta"])
                messages.success(request, _("Resposta registrada e enviada por email."))
        except ErroDeRegra as erro:
            messages.error(request, erro.mensagem)
        return redirect("denuncias:detalhe", denuncia.pk)


class _AbusoMixin(PoliticaMixin):
    politica_autorizacao = "administrador"

    def tem_permissao(self) -> bool:
        return politicas.pode_tratar(self.request.user)


class AbrirCasoView(_AbusoMixin, FormView):
    template_name = "denuncias/caso_abrir.html"
    form_class = FormularioDeCaso

    @cached_property
    def denuncia(self):
        return get_object_or_404(
            Denuncia.objects.visiveis_para(self.request.user).select_related("autor"),
            pk=self.kwargs["pk"],
        )

    def checar_objeto(self) -> None:
        self.denuncia  # noqa: B018

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "com_conta": self.denuncia.autor is not None}

    def get_context_data(self, **kwargs):
        conta = self.denuncia.autor
        sancao = Sancao(abuso.sancao_pelos_degraus(conta))
        return {
            **super().get_context_data(**kwargs),
            "denuncia": self.denuncia,
            "impedimento": abuso.motivo_para_nao_abrir(self.denuncia),
            "sancao_pelos_degraus": sancao.label,
            "casos_anteriores": abuso.casos_que_contam(conta).count() if conta else 0,
        }

    def form_valid(self, form):
        dados = form.cleaned_data
        try:
            caso = abuso.abrir_caso(
                self.request.user,
                self.denuncia,
                criterio=dados["criterio"],
                motivo=dados["motivo"],
                grave=dados["grave"],
                sancao_grave=dados.get("sancao_grave", ""),
                indicio_de_crime=dados["indicio_de_crime"],
            )
        except ErroDeRegra as erro:
            messages.error(self.request, erro.mensagem)
            return redirect("denuncias:detalhe", self.denuncia.pk)
        messages.success(self.request, _("Caso aberto. A pessoa foi avisada."))
        return redirect("denuncias:caso", caso.pk)


class CasosView(_AbusoMixin, ListView):
    template_name = "denuncias/casos.html"
    context_object_name = "casos"
    paginate_by = 50

    def get_queryset(self):
        return CasoDeAbuso.objects.select_related("conta")


class CasoView(_AbusoMixin, DetailView):
    template_name = "denuncias/caso.html"
    context_object_name = "caso"

    def get_queryset(self):
        return CasoDeAbuso.objects.select_related("conta", "denuncia", "recurso")

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        if not self.object.decisao:
            contexto.setdefault("form", FormularioDeDecisao())
        contexto["vigencia"] = self.object.vigencia if self.object.conta else None
        return contexto

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        form = FormularioDeDecisao(request.POST)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))
        try:
            abuso.decidir_recurso(
                request.user,
                self.object,
                manter=form.cleaned_data["decisao"] == "manter",
                texto=form.cleaned_data["texto"],
            )
        except ErroDeRegra as erro:
            messages.error(request, erro.mensagem)
        else:
            messages.success(request, _("Recurso decidido. A pessoa foi avisada."))
        return redirect("denuncias:caso", self.object.pk)
