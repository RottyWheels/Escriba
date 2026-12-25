"""Views do módulo redacoes. A regra fica em `politicas` e `servicos`; aqui só HTTP.

Ordem das checagens (ADR 0017): anônimo vai para o login (middleware); perfil
sem permissão recebe 403 (mixin); objeto fora do escopo `visiveis_para` recebe
404; ação proibida sobre um objeto visível recebe 403.
"""

from allauth.core import ratelimit
from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.views.generic import FormView, ListView, TemplateView, View

from escriba.atividades import servicos as atividades
from escriba.contas import servicos as contas
from escriba.contas.servicos import PoliticaMixin
from escriba.nucleo.paginacao import parametros_sem_pagina

from . import politicas, servicos
from .formularios import FormularioDePrazo, FormularioDeRascunho, FormularioDeRedacao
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


def _versoes_por_atividade(user, atividade_ids) -> dict[int, list[Redacao]]:
    """As versões do aluno em cada atividade, da primeira à última."""
    versoes: dict[int, list[Redacao]] = {}
    consulta = Redacao.objects.visiveis_para(user).filter(atividade_id__in=atividade_ids)
    for redacao in consulta.order_by("versao"):
        versoes.setdefault(redacao.atividade_id, []).append(redacao)
    return versoes


def _base_para_reescrever(user, versoes: list[Redacao]) -> Redacao | None:
    """A versão corrigida a partir da qual o aluno pode escrever agora (ADR 0051)."""
    if not versoes:
        return None
    ultima = versoes[-1]
    base = versoes[-2] if ultima.aguardando and len(versoes) > 1 else ultima
    return base if servicos.pode_reescrever(user, base) else None


def _item_da_atividade(user, atividade, versoes, agora, prazo) -> dict:
    redacao = versoes[-1] if versoes else None
    base = _base_para_reescrever(user, versoes)
    return {
        "atividade": atividade,
        "prazo": prazo,
        "redacao": redacao,
        "primeira": versoes[0] if versoes else None,
        "base_da_reescrita": base,
        "editando_reescrita": base is not None and base != redacao,
        # O envio dentro do prazo é sempre da primeira versão.
        "pode_enviar": (redacao is None or not redacao.reescrita)
        and politicas.pode_enviar(user, atividade, redacao, agora, prazo=prazo),
    }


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
        versoes = _versoes_por_atividade(user, [a.pk for a in visiveis])
        com_rascunho = servicos.atividades_com_rascunho(user)
        # Com mais de uma turma, cada atividade diz de qual é (ADR 0049).
        turmas = _turmas_por_atividade(user, visiveis)
        prazos = atividades.prazos_do_aluno(user.pk, visiveis)
        itens = [
            {
                **_item_da_atividade(
                    user, atividade, versoes.get(atividade.pk, []), agora, prazos[atividade.pk]
                ),
                "turmas": turmas.get(atividade.pk, ""),
                "tem_rascunho": atividade.pk in com_rascunho,
            }
            for atividade in visiveis
        ]
        return {
            **super().get_context_data(**kwargs),
            "aprovado": politicas.pode_enviar_redacoes(user),
            "abertas": sorted(
                (i for i in itens if agora < i["prazo"]),
                key=lambda i: i["prazo"],
            ),
            "encerradas": sorted(
                (i for i in itens if i["prazo"] <= agora),
                key=lambda i: i["prazo"],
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
            .filter(atividade_id=self.atividade.pk, versao=1)
            .first()
        )

    @cached_property
    def prazo(self):
        return atividades.prazo_do_aluno(self.atividade, self.request.user.pk)

    def checar_objeto(self) -> None:
        if not politicas.pode_enviar(
            self.request.user, self.atividade, self.redacao, timezone.now(), prazo=self.prazo
        ):
            raise PermissionDenied


class EnviarView(AtividadeAbertaMixin, FormView):
    """RF15, RF16 e RF31: primeiro envio e edição dentro do prazo, em texto ou PDF.
    Atividade fora da turma do aluno dá 404; prazo encerrado ou correção começada, 403."""

    form_class = FormularioDeRedacao
    template_name = "redacoes/enviar.html"
    mensagem_de_envio = _(
        "Redação enviada. Você pode editar até o prazo, se a correção não tiver começado."
    )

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
        prazo = self.prazo
        return {
            **super().get_context_data(**kwargs),
            "atividade": self.atividade,
            "prazo": prazo,
            # Dias de calendário no fuso do site; na reescrita o prazo já passou.
            "dias_restantes": max((timezone.localdate(prazo) - timezone.localdate()).days, 0),
            "textos": self.atividade.textos_em_ordem(),
            "redacao": self.redacao,
            "rascunho": self.rascunho,
            "url_rascunho": reverse("redacoes:rascunho", args=[self.atividade.pk]),
            "url_descartar": reverse("redacoes:descartar_rascunho", args=[self.atividade.pk]),
        }

    def gravar(self, envio) -> Redacao:
        return servicos.enviar(self.request.user, self.atividade, **envio)

    def form_valid(self, form):
        envio = form.envio()
        # Cada PDF roda um processo no servidor: limite por usuário (ADR 0066).
        if envio.get("arquivo") and not ratelimit.consume(
            self.request, action="pdf_envio", user=self.request.user
        ):
            form.add_error(None, _("Muitos envios de PDF seguidos. Tente de novo mais tarde."))
            return self.form_invalid(form)
        try:
            redacao = self.gravar(envio)
        except ErroDeRegra as erro:
            form.add_error(None, forms.ValidationError(erro.mensagem, code=erro.codigo))
            return self.form_invalid(form)
        messages.success(self.request, self.mensagem_de_envio)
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
                rascunho = self.salvar(form.cleaned_data["texto"])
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
        return self.voltar()

    def salvar(self, texto):
        return servicos.salvar_rascunho(self.request.user, self.atividade, texto)

    def voltar(self):
        return redirect("redacoes:enviar", pk=self.atividade.pk)


class DescartarRascunhoView(AtividadeAbertaMixin, View):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        servicos.descartar_rascunho(request.user, self.atividade)
        messages.success(request, _("Rascunho descartado."))
        return self.voltar()

    def voltar(self):
        return redirect("redacoes:enviar", pk=self.atividade.pk)


# ---------------------------------------------------------------- reescrita
class ReescritaMixin(AlunoMixin):
    """ADR 0051: a versão corrigida (`pk`) e a que vem depois dela. Redação de outra
    pessoa dá 404; o que não pode ser reescrito, 403."""

    politica_autorizacao = "aluno autor, versão anterior corrigida, turma ativa"

    @cached_property
    def base(self) -> Redacao:
        return get_object_or_404(
            Redacao.objects.visiveis_para(self.request.user).select_related("atividade", "turma"),
            pk=self.kwargs["pk"],
        )

    @cached_property
    def atividade(self):
        return self.base.atividade

    @cached_property
    def redacao(self) -> Redacao | None:
        return servicos.versao_seguinte(self.base)

    def checar_objeto(self) -> None:
        if not politicas.pode_reescrever(self.request.user, self.base, self.redacao):
            raise PermissionDenied


class ReescreverView(ReescritaMixin, EnviarView):
    mensagem_de_envio = _("Reescrita enviada.")

    def get_initial(self):
        if self.rascunho is not None:
            return super().get_initial()
        # A escrita começa do texto da última versão enviada.
        atual = self.redacao or self.base
        return {"formato": atual.formato, "texto": atual.texto or ""}

    @cached_property
    def rascunho(self):
        return servicos.rascunho_pendente(
            self.request.user, self.atividade, self.redacao or self.base
        )

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "base": self.base,
            "url_rascunho": reverse("redacoes:rascunho_reescrita", args=[self.base.pk]),
            "url_descartar": reverse("redacoes:descartar_rascunho_reescrita", args=[self.base.pk]),
        }

    def gravar(self, envio) -> Redacao:
        return servicos.reescrever(self.request.user, self.base, **envio)


class RascunhoDaReescritaView(ReescritaMixin, RascunhoView):
    def salvar(self, texto):
        return servicos.salvar_rascunho_da_reescrita(self.request.user, self.base, texto)

    def voltar(self):
        return redirect("redacoes:reescrever", pk=self.base.pk)


class DescartarRascunhoDaReescritaView(ReescritaMixin, DescartarRascunhoView):
    def voltar(self):
        return redirect("redacoes:reescrever", pk=self.base.pk)


class MinhasRedacoesView(AlunoMixin, ListView):
    """RF18: todas as redações do aluno, com o status."""

    template_name = "redacoes/minhas_redacoes.html"
    context_object_name = "redacoes"

    def get_queryset(self):
        return (
            Redacao.objects.visiveis_para(self.request.user)
            .select_related("atividade")
            .order_by("-atividade__prazo_em", "atividade_id", "-versao")
        )


# -------------------------------------------------------------- professor
class RedacaoListaView(ProfessorMixin, ListView):
    """RF19: redações das turmas do professor, com autor, hora do envio e status,
    filtradas por atividade, turma e situação e em páginas (ADR 0055). Só nomes:
    abrir a redação é auditado."""

    template_name = "redacoes/redacao_lista.html"
    context_object_name = "redacoes"
    paginate_by = 50

    @cached_property
    def atividades(self):
        return atividades.atividades_visiveis_para(self.request.user).order_by("-prazo_em")

    @cached_property
    def turmas(self):
        """Todas as do professor, arquivadas incluídas: as redações delas continuam aqui."""
        return contas.turmas_do_professor(self.request.user)

    def _escolhida_por_id(self, parametro, consulta):
        """O item de `consulta` pedido na URL; valor de fora dela é ignorado."""
        valor = self.request.GET.get(parametro, "")
        if not valor.isdecimal():
            return None
        return consulta.filter(pk=int(valor)).first()

    @cached_property
    def atividade_escolhida(self):
        return self._escolhida_por_id("atividade", self.atividades)

    @cached_property
    def turma_escolhida(self):
        return self._escolhida_por_id("turma", self.turmas)

    @cached_property
    def situacao_escolhida(self) -> str:
        valor = self.request.GET.get("situacao", "")
        return valor if valor in servicos.Status.values else ""

    def get_queryset(self):
        redacoes = Redacao.objects.visiveis_para(self.request.user).select_related(
            "aluno", "atividade", "turma"
        )
        if self.atividade_escolhida is not None:
            redacoes = redacoes.filter(atividade=self.atividade_escolhida)
        if self.turma_escolhida is not None:
            redacoes = redacoes.filter(turma=self.turma_escolhida)
        if self.situacao_escolhida:
            redacoes = redacoes.filter(status=self.situacao_escolhida)
        # A atividade no meio desempata prazos iguais: a ordem entre páginas é estável.
        return redacoes.order_by(
            "-atividade__prazo_em", "atividade_id", "aluno__nome", "aluno_id", "versao"
        )

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "atividades": self.atividades,
            "atividade_escolhida": self.atividade_escolhida,
            "turmas": self.turmas,
            "turma_escolhida": self.turma_escolhida,
            "situacoes": servicos.Status.choices,
            "situacao_escolhida": self.situacao_escolhida,
            "filtrada": bool(
                self.atividade_escolhida or self.turma_escolhida or self.situacao_escolhida
            ),
            "parametros": parametros_sem_pagina(self.request),
        }


class PrazosView(ProfessorMixin, FormView):
    """Prazo por aluno (ADR 0058): o professor estende o prazo de uma atividade para um
    aluno das turmas dele, ou cancela a extensão. Atividade fora do escopo dá 404."""

    form_class = FormularioDePrazo
    template_name = "redacoes/prazos.html"

    @cached_property
    def atividade(self):
        return get_object_or_404(
            atividades.atividades_visiveis_para(self.request.user), pk=self.kwargs["pk"]
        )

    def checar_objeto(self) -> None:
        self.atividade  # noqa: B018  (404 se a atividade estiver fora do escopo)

    @cached_property
    def alunos(self):
        return list(contas.alunos_do_professor(self.request.user, self.atividade.turmas.all()))

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "alunos": self.alunos}

    def get_context_data(self, **kwargs):
        prazos = atividades.prazos_estendidos(self.atividade, [a.pk for a in self.alunos])
        return {
            **super().get_context_data(**kwargs),
            "atividade": self.atividade,
            "tem_alunos": bool(self.alunos),
            "estendidos": [(a, prazos[a.pk]) for a in self.alunos if a.pk in prazos],
        }

    def form_valid(self, form):
        try:
            servicos.estender_prazo(
                self.request.user,
                self.atividade,
                int(form.cleaned_data["aluno"]),
                form.cleaned_data["prazo_em"],
            )
        except ErroDeRegra as erro:
            form.add_error(None, forms.ValidationError(erro.mensagem, code=erro.codigo))
            return self.form_invalid(form)
        messages.success(self.request, _("Prazo estendido."))
        return redirect("redacoes:prazos", pk=self.atividade.pk)


class RemoverPrazoView(PrazosView):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        try:
            atividades.remover_prazo_estendido(request.user, self.atividade, kwargs["aluno_id"])
        except ErroDeRegra as erro:
            messages.error(request, erro.mensagem)
        else:
            messages.success(request, _("Extensão cancelada."))
        return redirect("redacoes:prazos", pk=self.atividade.pk)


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
        e_autor = redacao.aluno_id == user.pk
        versoes = servicos.versoes(user, redacao)
        base = _base_para_reescrever(user, versoes) if e_autor else None
        prazo = servicos.prazo_da_redacao(redacao)
        return {
            **super().get_context_data(**kwargs),
            "redacao": redacao,
            "prazo": prazo,
            "e_autor": e_autor,
            "pode_editar": e_autor
            and not redacao.reescrita
            and politicas.pode_enviar(
                user, redacao.atividade, redacao, timezone.now(), prazo=prazo
            ),
            "pode_corrigir": servicos.pode_corrigir(user, redacao),
            "versoes": versoes if len(versoes) > 1 else [],
            "base_da_reescrita": base,
            "editando_reescrita": base is not None and base != versoes[-1],
        }


class RedacaoPdfView(RedacaoMixin, View):
    """Serve o PDF sanitizado (ADR 0017): só a quem vê a redação, com nome genérico,
    sem cache e com `Content-Security-Policy: sandbox`. Todo download é auditado."""

    http_method_names = ["get"]

    def get(self, request, *args, **kwargs):
        redacao = self.redacao
        if redacao.formato != Formato.PDF:
            raise Http404
        # `limit_get`: sem ele o allauth não conta pedidos GET.
        if recusa := ratelimit.consume_or_429(
            request, action="pdf_baixado", user=request.user, limit_get=True
        ):
            return recusa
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
