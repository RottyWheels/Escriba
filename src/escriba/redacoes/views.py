"""Views do módulo redacoes. A regra fica em `politicas` e `servicos`; aqui só HTTP.

Ordem das checagens (ADR 0017): anônimo vai para o login (middleware); perfil
sem permissão recebe 403 (mixin); objeto fora do escopo `visiveis_para` recebe
404; ação proibida sobre um objeto visível recebe 403.
"""

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.views.generic import FormView, ListView, TemplateView, View

from escriba.atividades import servicos as atividades
from escriba.contas import servicos as contas
from escriba.contas.servicos import PoliticaMixin

from . import politicas, servicos
from .formularios import FormularioDeRascunho, FormularioDeRedacao
from .models import Formato, Redacao
from .servicos import ErroDeRegra


class AlunoMixin(PoliticaMixin):
    politica_autorizacao = "aluno"

    def tem_permissao(self) -> bool:
        return contas.e_aluno(self.request.user)


class ProfessorMixin(PoliticaMixin):
    politica_autorizacao = "professor aprovado"

    def tem_permissao(self) -> bool:
        return politicas.pode_ver_redacoes_recebidas(self.request.user)


def _redacoes_por_atividade(user, atividade_ids) -> dict[int, Redacao]:
    redacoes = Redacao.objects.visiveis_para(user).filter(atividade_id__in=atividade_ids)
    return {redacao.atividade_id: redacao for redacao in redacoes}


def _turmas_por_atividade(user, visiveis) -> dict[int, str]:
    """Os nomes das turmas do aluno em cada atividade; vazio se ele tem uma turma só."""
    nomes = dict(contas.turmas_do_aluno(user).values_list("pk", "nome"))
    if len(nomes) < 2:
        return {}
    return {
        atividade.pk: ", ".join(nomes[t.pk] for t in atividade.turmas.all() if t.pk in nomes)
        for atividade in visiveis
    }


# ------------------------------------------------------------------ aluno
class MinhasAtividadesView(AlunoMixin, TemplateView):
    """RF12, RF13 e RF17: atividades abertas e encerradas da turma, com o botão
    "Enviar" ou "Editar envio" e a hora do primeiro envio. Aluno pendente ou recusado
    vê só o aviso, nenhuma atividade (RN04)."""

    template_name = "redacoes/minhas_atividades.html"

    def get_context_data(self, **kwargs):
        user = self.request.user
        agora = timezone.now()
        visiveis = list(atividades.atividades_visiveis_para(user).prefetch_related("turmas"))
        redacoes = _redacoes_por_atividade(user, [a.pk for a in visiveis])
        com_rascunho = servicos.atividades_com_rascunho(user)
        # Com mais de uma turma, cada atividade diz de qual é (ADR 0049).
        turmas = _turmas_por_atividade(user, visiveis)
        itens = [
            {
                "turmas": turmas.get(atividade.pk, ""),
                "atividade": atividade,
                "redacao": redacoes.get(atividade.pk),
                "tem_rascunho": atividade.pk in com_rascunho,
                "pode_enviar": politicas.pode_enviar(
                    user, atividade, redacoes.get(atividade.pk), agora
                ),
            }
            for atividade in visiveis
        ]
        return {
            **super().get_context_data(**kwargs),
            "aprovado": politicas.pode_enviar_redacoes(user),
            "abertas": sorted(
                (i for i in itens if agora < i["atividade"].prazo_em),
                key=lambda i: i["atividade"].prazo_em,
            ),
            "encerradas": sorted(
                (i for i in itens if i["atividade"].prazo_em <= agora),
                key=lambda i: i["atividade"].prazo_em,
                reverse=True,
            ),
        }


class AtividadeAbertaMixin(AlunoMixin):
    """A atividade e a redação do aluno, para enviar ou guardar rascunho. Fora da turma
    do aluno dá 404; prazo encerrado ou correção começada, 403."""

    politica_autorizacao = "aluno aprovado na turma, atividade aberta, correção não começada"

    @cached_property
    def atividade(self):
        return get_object_or_404(
            atividades.atividades_visiveis_para(self.request.user), pk=self.kwargs["pk"]
        )

    @cached_property
    def redacao(self) -> Redacao | None:
        return (
            Redacao.objects.visiveis_para(self.request.user)
            .filter(atividade_id=self.atividade.pk)
            .first()
        )

    def checar_objeto(self) -> None:
        if not politicas.pode_enviar(
            self.request.user, self.atividade, self.redacao, timezone.now()
        ):
            raise PermissionDenied


class EnviarView(AtividadeAbertaMixin, FormView):
    """RF15, RF16 e RF31: primeiro envio e edição dentro do prazo, em texto ou PDF.
    Atividade fora da turma do aluno dá 404; prazo encerrado ou correção começada, 403."""

    form_class = FormularioDeRedacao
    template_name = "redacoes/enviar.html"

    @cached_property
    def rascunho(self):
        return servicos.rascunho_pendente(self.request.user, self.atividade, self.redacao)

    def get_initial(self):
        redacao, rascunho = self.redacao, self.rascunho
        if rascunho is not None:
            return {"formato": Formato.TEXTO, "texto": rascunho.texto}
        if redacao is None:
            return {}
        # RF16: a edição começa com o último texto enviado.
        return {"formato": redacao.formato, "texto": redacao.texto or ""}

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "atividade": self.atividade,
            "redacao": self.redacao,
            "rascunho": self.rascunho,
        }

    def form_valid(self, form):
        try:
            redacao = servicos.enviar(self.request.user, self.atividade, **form.envio())
        except ErroDeRegra as erro:
            form.add_error(None, forms.ValidationError(erro.mensagem, code=erro.codigo))
            return self.form_invalid(form)
        messages.success(self.request, _("Redação enviada."))
        return redirect("redacoes:detalhe", pk=redacao.pk)


class RascunhoView(AtividadeAbertaMixin, View):
    """Guarda o rascunho (ADR 0050). O JavaScript pede JSON; o botão "Salvar rascunho",
    sem JavaScript, volta para a tela de envio."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        quer_json = request.accepts("application/json") and not request.accepts("text/html")
        # Quem entrou com outra conta nesta máquina não grava o texto de quem estava.
        if request.POST.get("autor", str(request.user.pk)) != str(request.user.pk):
            raise PermissionDenied
        form = FormularioDeRascunho(request.POST)
        erro = None
        rascunho = None
        if not form.is_valid():
            erro = " ".join(form.errors["texto"])
        else:
            try:
                rascunho = servicos.salvar_rascunho(
                    request.user, self.atividade, form.cleaned_data["texto"]
                )
            except ErroDeRegra as recusa:
                erro = recusa.mensagem
        if quer_json:
            if erro:
                return JsonResponse({"erro": erro}, status=400)
            salvo_em = rascunho and timezone.localtime(rascunho.salvo_em).strftime("%H:%M")
            return JsonResponse({"salvo_em": salvo_em})
        if erro:
            messages.error(request, erro)
        elif rascunho:
            messages.success(request, _("Rascunho salvo. A redação ainda não foi enviada."))
        return redirect("redacoes:enviar", pk=self.atividade.pk)


class DescartarRascunhoView(AtividadeAbertaMixin, View):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        servicos.descartar_rascunho(request.user, self.atividade)
        messages.success(request, _("Rascunho descartado."))
        return redirect("redacoes:enviar", pk=self.atividade.pk)


class MinhasRedacoesView(AlunoMixin, ListView):
    """RF18: todas as redações do aluno, com o status."""

    template_name = "redacoes/minhas_redacoes.html"
    context_object_name = "redacoes"

    def get_queryset(self):
        return Redacao.objects.visiveis_para(self.request.user).select_related("atividade")


# -------------------------------------------------------------- professor
class RedacaoListaView(ProfessorMixin, ListView):
    """RF19: redações das turmas do professor, todas ou de uma atividade, com autor,
    hora do envio e se já foram corrigidas. Só nomes: abrir a redação é auditado."""

    template_name = "redacoes/redacao_lista.html"
    context_object_name = "redacoes"

    @cached_property
    def atividades(self):
        return atividades.atividades_visiveis_para(self.request.user).order_by("-prazo_em")

    @cached_property
    def atividade_escolhida(self):
        valor = self.request.GET.get("atividade", "")
        if not valor.isdigit():
            return None
        return self.atividades.filter(pk=int(valor)).first()

    def get_queryset(self):
        redacoes = Redacao.objects.visiveis_para(self.request.user).select_related(
            "aluno", "atividade", "turma"
        )
        if self.atividade_escolhida is not None:
            redacoes = redacoes.filter(atividade=self.atividade_escolhida)
        return redacoes.order_by("-atividade__prazo_em", "aluno__nome", "id")

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "atividades": self.atividades,
            "atividade_escolhida": self.atividade_escolhida,
        }


# --------------------------------------------------- aluno autor e professor
class RedacaoMixin(PoliticaMixin):
    """Aluno autor e professor atual da turma gravada; fora do escopo dá 404."""

    politica_autorizacao = "aluno autor ou professor da turma (escopo visiveis_para)"

    def tem_permissao(self) -> bool:
        user = self.request.user
        return contas.e_aluno(user) or politicas.pode_ver_redacoes_recebidas(user)

    @cached_property
    def redacao(self) -> Redacao:
        return get_object_or_404(
            Redacao.objects.visiveis_para(self.request.user).select_related(
                "aluno", "atividade", "turma"
            ),
            pk=self.kwargs["pk"],
        )

    def checar_objeto(self) -> None:
        self.redacao  # noqa: B018  (404 se a redação estiver fora do escopo)


class RedacaoDetalheView(RedacaoMixin, TemplateView):
    template_name = "redacoes/redacao_detalhe.html"

    def get(self, request, *args, **kwargs):
        servicos.registrar_acesso(request.user, self.redacao)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        user, redacao = self.request.user, self.redacao
        return {
            **super().get_context_data(**kwargs),
            "redacao": redacao,
            "e_autor": redacao.aluno_id == user.pk,
            "pode_editar": redacao.aluno_id == user.pk
            and politicas.pode_enviar(user, redacao.atividade, redacao, timezone.now()),
            "pode_corrigir": politicas.pode_corrigir(user, redacao),
        }


class RedacaoPdfView(RedacaoMixin, View):
    """Serve o PDF sanitizado (ADR 0017): só a quem vê a redação, com nome genérico,
    sem cache e com `Content-Security-Policy: sandbox`. Todo download é auditado."""

    http_method_names = ["get"]

    def get(self, request, *args, **kwargs):
        redacao = self.redacao
        if redacao.formato != Formato.PDF:
            raise Http404
        servicos.registrar_acesso_ao_pdf(request.user, redacao)
        resposta = FileResponse(
            servicos.abrir_pdf(redacao),
            content_type="application/pdf",
            as_attachment=True,
            filename="redacao.pdf",
        )
        resposta["X-Content-Type-Options"] = "nosniff"
        resposta["Cache-Control"] = "private, no-store"
        resposta["Content-Security-Policy"] = "sandbox"
        return resposta
