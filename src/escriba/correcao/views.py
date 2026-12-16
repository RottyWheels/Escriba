"""Views do módulo correcao. A regra fica em `politicas` e `servicos`; aqui só HTTP.

Ordem das checagens (ADR 0017): anônimo vai para o login (middleware); perfil
sem permissão recebe 403 (mixin); redação fora do escopo `visiveis_para`
recebe 404; ação proibida sobre uma redação visível recebe 403. As ações são
POST e voltam para a tela da correção com uma mensagem (PRG).
"""

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from django.views.generic import TemplateView, View

from escriba.contas import servicos as contas
from escriba.contas.servicos import PoliticaMixin
from escriba.redacoes import servicos as redacoes

from . import marcacao, politicas, servicos
from .formularios import NOMES_DAS_COMPETENCIAS, FormularioDeMarcador, FormularioDeNotas
from .models import Correcao, Marcador, MarcadorTipo
from .servicos import ErroDeRegra


class RedacaoMixin(PoliticaMixin):
    """Carrega a redação pelo escopo de `redacoes`: fora dele, 404."""

    @cached_property
    def redacao(self):
        return get_object_or_404(
            redacoes.redacoes_visiveis_para(self.request.user).select_related(
                "aluno", "atividade", "turma"
            ),
            pk=self.kwargs["pk"],
        )

    @cached_property
    def correcao(self) -> Correcao | None:
        return Correcao.objects.filter(redacao=self.redacao).first()


class CorrecaoMixin(RedacaoMixin):
    """Professor atual da turma gravada na redação (RS04)."""

    politica_autorizacao = "professor da turma (escopo visiveis_para)"

    def tem_permissao(self) -> bool:
        return redacoes.pode_ver_redacoes_recebidas(self.request.user)

    def checar_objeto(self) -> None:
        if politicas.aguarda_o_prazo(self.request.user, self.redacao):
            raise PermissionDenied(politicas.mensagem_do_prazo(self.redacao))
        if not politicas.pode_corrigir(self.request.user, self.redacao):
            raise PermissionDenied

    def voltar(self, ancora: str = "", consulta: str = ""):
        url = reverse("correcao:corrigir", args=[self.redacao.pk])
        if consulta:
            url = f"{url}?{consulta}"
        return redirect(f"{url}#{ancora}" if ancora else url)


def _marcadores(correcao: Correcao | None) -> list[Marcador]:
    """Marcadores na ordem de leitura, cada um com o número exibido ao lado (RNF12)."""
    if correcao is None:
        return []
    lista = list(correcao.marcadores.select_related("tipo"))
    for numero, marcador in enumerate(lista, 1):
        marcador.numero = numero
        if marcador.no_texto:
            marcador.trecho = correcao.redacao.texto[marcador.inicio : marcador.fim]
    return lista


def _contexto_da_correcao(redacao, correcao) -> dict:
    marcadores = _marcadores(correcao)
    return {
        "redacao": redacao,
        "correcao": correcao,
        "marcadores": marcadores,
        "pedacos": marcacao.pedacos(redacao.texto, marcadores) if redacao.texto else [],
        "notas": list(zip(NOMES_DAS_COMPETENCIAS, correcao.notas(), strict=True))
        if correcao
        else [],
        "areas_por_pagina": {
            pagina: [m for m in marcadores if m.pagina == pagina]
            for pagina in range(1, (redacao.pdf_paginas or 0) + 1)
        },
    }


# ------------------------------------------------------------- professor
class CorrigirView(CorrecaoMixin, TemplateView):
    """RF20 a RF27 e RF32: o texto (ou o PDF), o aluno, a turma, os marcadores e as notas."""

    template_name = "correcao/corrigir.html"

    def get(self, request, *args, **kwargs):
        redacoes.registrar_acesso(request.user, self.redacao)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        redacao, correcao = self.redacao, self.correcao
        inicial = {"comentario": correcao.comentario} if correcao else {}
        if correcao:
            inicial.update(zip(servicos.COMPETENCIAS, correcao.notas(), strict=True))
        return {
            **super().get_context_data(**kwargs),
            **_contexto_da_correcao(redacao, correcao),
            "pode_editar": politicas.pode_editar(self.request.user, redacao),
            "concluida": redacao.status == redacoes.Status.CONCLUIDA,
            "tipos": MarcadorTipo.objects.all(),
            "form_marcador": FormularioDeMarcador(),
            "marcar_aberto": self.request.GET.get("marcar") == "aberto",
            "form_notas": FormularioDeNotas(initial=inicial),
        }


class MarcarView(CorrecaoMixin, View):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        form = FormularioDeMarcador(request.POST)
        redacao = self.redacao
        try:
            if not form.is_valid():
                raise forms.ValidationError(_primeiro_erro(form), code="dados_invalidos")
            dados = form.cleaned_data
            comum = {"tipo": dados["tipo"], "comentario": dados["comentario"]}
            if redacao.formato == "pdf":
                criados = [servicos.marcar_area(request.user, redacao, **comum, **form.area())]
            else:
                inicio, fim = form.trecho_em(redacao.texto)
                criados = servicos.marcar_trecho(
                    request.user, redacao, inicio=inicio, fim=fim, **comum
                )
        except (ErroDeRegra, forms.ValidationError) as erro:
            messages.error(request, _mensagem(erro))
            return self.voltar("marcar", consulta="marcar=aberto")
        if len(criados) > 1:
            messages.success(
                request,
                ngettext("%(n)s ocorrência marcada.", "%(n)s ocorrências marcadas.", len(criados))
                % {"n": len(criados)},
            )
        else:
            messages.success(request, _("Marcador adicionado."))
        return self.voltar("marcadores")


class ExcluirMarcadorView(CorrecaoMixin, View):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        marcador = get_object_or_404(
            Marcador, pk=self.kwargs["marcador"], correcao__redacao=self.redacao
        )
        try:
            apagados = servicos.excluir_marcador(request.user, marcador)
        except ErroDeRegra as erro:
            messages.error(request, _mensagem(erro))
        else:
            texto = ngettext("Marcador removido.", "%(n)s marcadores removidos.", apagados) % {
                "n": apagados
            }
            messages.success(request, texto)
        return self.voltar("marcadores")


class NotasView(CorrecaoMixin, View):
    """Salva as notas e o comentário geral; com `acao=concluir`, conclui em seguida."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        form = FormularioDeNotas(request.POST)
        concluir = request.POST.get("acao") == "concluir"
        try:
            if not form.is_valid():
                raise forms.ValidationError(_primeiro_erro(form), code="dados_invalidos")
            servicos.salvar_notas(
                request.user,
                self.redacao,
                notas=form.notas(),
                comentario=form.cleaned_data["comentario"],
            )
            if concluir:
                servicos.concluir(request.user, self.redacao)
        except (ErroDeRegra, forms.ValidationError) as erro:
            messages.error(request, _mensagem(erro))
            return self.voltar("notas")
        if concluir:
            messages.success(request, _("Correção concluída. O aluno já pode ver o resultado."))
        else:
            messages.success(request, _("Notas salvas."))
        return self.voltar("notas")


class ReabrirView(CorrecaoMixin, View):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        try:
            servicos.reabrir(request.user, self.redacao)
        except (ErroDeRegra, Correcao.DoesNotExist):
            messages.error(request, _("Só uma correção concluída pode ser reaberta."))
        else:
            messages.success(
                request, _("Correção reaberta. O aluno deixa de ver o resultado até você concluir.")
            )
        return self.voltar()


# ------------------------------------------------------------------ resultado
class ResultadoMixin(RedacaoMixin):
    """RF28 e RF29: o aluno autor depois de concluída; o professor da turma, sempre.
    Para o aluno, a correção em rascunho não existe (404, RN14)."""

    politica_autorizacao = "aluno autor (correção concluída) ou professor da turma"

    def tem_permissao(self) -> bool:
        user = self.request.user
        return contas.e_aluno(user) or redacoes.pode_ver_redacoes_recebidas(user)

    def checar_objeto(self) -> None:
        if not politicas.pode_ver_resultado(self.request.user, self.redacao):
            raise Http404
        if self.correcao is None:
            raise Http404


class ResultadoView(ResultadoMixin, TemplateView):
    template_name = "correcao/resultado.html"

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            **_contexto_da_correcao(self.redacao, self.correcao),
            "e_autor": self.redacao.aluno_id == self.request.user.pk,
            # Canal de denúncia (ADR 0020), já apontando para esta correção.
            "url_denuncia": f"{reverse('denuncias:nova')}?redacao={self.redacao.pk}",
        }


class ResultadoPdfView(ResultadoMixin, View):
    """RF33: o PDF da redação com as áreas marcadas desenhadas, com os cabeçalhos do
    PDF original (ADR 0017). O download entra na auditoria como o do PDF."""

    http_method_names = ["get"]

    def get(self, request, *args, **kwargs):
        if self.redacao.formato != "pdf":
            raise Http404
        try:
            conteudo = servicos.pdf_marcado(self.redacao, self.correcao)
        except ErroDeRegra as erro:
            messages.error(request, _mensagem(erro))
            return redirect("correcao:resultado", self.redacao.pk)
        redacoes.registrar_acesso_ao_pdf(request.user, self.redacao)
        resposta = HttpResponse(conteudo, content_type="application/pdf")
        resposta["Content-Disposition"] = 'attachment; filename="redacao-corrigida.pdf"'
        resposta["X-Content-Type-Options"] = "nosniff"
        resposta["Cache-Control"] = "private, no-store"
        resposta["Content-Security-Policy"] = "sandbox"
        return resposta


# ------------------------------------------------------------------ apoio
def _primeiro_erro(form) -> str:
    for erros in form.errors.values():
        return erros[0]
    return _("Confira os dados.")  # pragma: no cover


def _mensagem(erro) -> str:
    if isinstance(erro, forms.ValidationError):
        return erro.messages[0]
    return str(erro)
