"""Views do módulo correcao. A regra fica em `politicas` e `servicos`; aqui só HTTP.

Ordem das checagens (ADR 0017): anônimo vai para o login (middleware); perfil
sem permissão recebe 403 (mixin); redação fora do escopo `visiveis_para`
recebe 404; ação proibida sobre uma redação visível recebe 403. As ações são
POST e voltam para a tela da correção com uma mensagem (PRG).
"""

from collections import Counter

from allauth.core import ratelimit
from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from django.views.generic import TemplateView, View

from escriba.contas import servicos as contas
from escriba.contas.servicos import PoliticaMixin
from escriba.redacoes import servicos as redacoes

from . import comparacao, estatisticas, marcacao, planilha, politicas, servicos
from .formularios import (
    NOMES_DAS_COMPETENCIAS,
    FormularioDeFiltroDeNotas,
    FormularioDeMarcador,
    FormularioDeNotas,
)
from .grade import DESCRICOES, MOTIVOS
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

    def voltar(self, ancora: str = ""):
        url = reverse("correcao:corrigir", args=[self.redacao.pk])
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
        "notas": [
            (rotulo, nota, descricoes.get(nota, ""))
            for rotulo, nota, descricoes in zip(
                NOMES_DAS_COMPETENCIAS, correcao.notas(), DESCRICOES, strict=True
            )
        ]
        if correcao
        else [],
        "motivo_zero": MOTIVOS.get(correcao.motivo_zero) if correcao else None,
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
        inicial = (
            {"comentario": correcao.comentario, "motivo_zero": correcao.motivo_zero}
            if correcao
            else {}
        )
        if correcao:
            inicial.update(zip(servicos.COMPETENCIAS, correcao.notas(), strict=True))
        return {
            **super().get_context_data(**kwargs),
            **_contexto_da_correcao(redacao, correcao),
            "pode_editar": politicas.pode_editar(self.request.user, redacao),
            "concluida": redacao.status == redacoes.Status.CONCLUIDA,
            "tipos": MarcadorTipo.objects.all(),
            "form_marcador": FormularioDeMarcador(),
            "form_notas": FormularioDeNotas(initial=inicial),
            "motivos_zero": MOTIVOS.values(),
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
            comum = {
                "tipo": dados["tipo"],
                "comentario": dados["comentario"],
                "versao_lida": request.POST.get("versao_lida"),
            }
            if redacao.formato == "pdf":
                criados = [servicos.marcar_area(request.user, redacao, **comum, **form.area())]
            else:
                inicio, fim = form.trecho_em(redacao.texto)
                criados = servicos.marcar_trecho(
                    request.user, redacao, inicio=inicio, fim=fim, **comum
                )
        except (ErroDeRegra, forms.ValidationError) as erro:
            messages.error(request, _mensagem(erro))
            # Sem âncora: a página volta no topo, onde a mensagem de erro aparece.
            return self.voltar()
        if len(criados) > 1:
            messages.success(
                request,
                ngettext("%(n)s ocorrência marcada.", "%(n)s ocorrências marcadas.", len(criados))
                % {"n": len(criados)},
            )
        else:
            messages.success(request, _("Marcador adicionado."))
        return self.voltar("redacao")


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
        return self.voltar("redacao")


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
                motivo_zero=form.cleaned_data["motivo_zero"],
                versao_lida=request.POST.get("versao_lida"),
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

    def get(self, request, *args, **kwargs):
        redacoes.registrar_acesso(request.user, self.redacao)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            **_contexto_da_correcao(self.redacao, self.correcao),
            "e_autor": self.redacao.aluno_id == self.request.user.pk,
            **self._painel_da_nota(),
            # Canal de denúncia (ADR 0020), já apontando para esta correção.
            "url_denuncia": f"{reverse('denuncias:nova')}?redacao={self.redacao.pk}",
            **self._reescrita(),
        }

    def _painel_da_nota(self) -> dict:
        """ADR 0071: os blocos por competência, os tipos marcados e, só para o autor, a
        diferença para a redação anterior."""
        correcao, user = self.correcao, self.request.user
        notas = correcao.notas() if correcao else []
        preenchidas = [nota for nota in notas if nota is not None]
        menor = min(preenchidas) if len(set(preenchidas)) > 1 else None
        competencias = [
            {
                "rotulo": rotulo,
                "nota": nota,
                "blocos": estatisticas.blocos(nota or 0),
                "mais_fraca": nota is not None and nota == menor,
                "descricao": descricoes.get(nota, ""),
            }
            for rotulo, nota, descricoes in zip(
                NOMES_DAS_COMPETENCIAS, notas, DESCRICOES, strict=False
            )
        ]
        usados = Counter(marcador.tipo for marcador in _marcadores(correcao))
        autor = self.redacao.aluno_id == user.pk
        return {
            "competencias_da_redacao": competencias,
            "tipos_usados": sorted(usados.items(), key=lambda item: item[0].ordem),
            "variacao": estatisticas.variacao_desde_a_anterior(user, self.redacao.pk)
            if autor
            else None,
        }

    def _reescrita(self) -> dict:
        """ADR 0051: o que o aluno pode fazer a partir deste resultado."""
        user, redacao = self.request.user, self.redacao
        if redacao.aluno_id != user.pk or not redacoes.pode_reescrever(user, redacao):
            return {}
        return {
            "pode_reescrever": True,
            "editando_reescrita": len(redacoes.versoes(user, redacao)) > redacao.versao,
        }


class ResultadoPdfView(ResultadoMixin, View):
    """RF33: o PDF da redação com as áreas marcadas desenhadas, com os cabeçalhos do
    PDF original (ADR 0017). O download entra na auditoria como o do PDF."""

    http_method_names = ["get"]

    def get(self, request, *args, **kwargs):
        if self.redacao.formato != "pdf":
            raise Http404
        # `limit_get`: sem ele o allauth não conta pedidos GET.
        if recusa := ratelimit.consume_or_429(
            request, action="pdf_marcado", user=request.user, limit_get=True
        ):
            return recusa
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


# ------------------------------------------------------------------ comparação
class CompararView(RedacaoMixin, TemplateView):
    """ADR 0051: uma reescrita ao lado da versão anterior. Cada correção só aparece para
    quem já a veria sozinha (o aluno, só concluída)."""

    politica_autorizacao = "aluno autor ou professor da turma (escopo visiveis_para)"
    template_name = "correcao/comparar.html"

    def tem_permissao(self) -> bool:
        user = self.request.user
        return contas.e_aluno(user) or redacoes.pode_ver_redacoes_recebidas(user)

    def checar_objeto(self) -> None:
        if not self.redacao.reescrita:
            raise Http404

    def get(self, request, *args, **kwargs):
        for redacao in self.par:
            redacoes.registrar_acesso(request.user, redacao)
        return super().get(request, *args, **kwargs)

    @cached_property
    def par(self):
        versoes = redacoes.versoes(self.request.user, self.redacao)
        anterior = next(v for v in versoes if v.versao == self.redacao.versao - 1)
        return anterior, self.redacao

    def get_context_data(self, **kwargs):
        user = self.request.user
        lados = []
        for redacao in self.par:
            correcao = Correcao.objects.visiveis_para(user).filter(redacao=redacao).first()
            lados.append(_contexto_da_correcao(redacao, correcao))
        antes, depois = lados
        textos = antes["redacao"].texto, depois["redacao"].texto
        diferencas = comparacao.diferencas(*textos) if all(textos) else None
        return {
            **super().get_context_data(**kwargs),
            "redacao": self.redacao,
            "e_autor": self.redacao.aluno_id == user.pk,
            "lados": lados,
            "notas": comparacao.notas_lado_a_lado(antes["correcao"], depois["correcao"]),
            "diferencas": diferencas,
            "sem_destaque": all(textos) and diferencas is None,
        }


# ------------------------------------------------------------------ painel de notas
class NotasMixin(PoliticaMixin):
    """Painel de notas (ADR 0044): só o professor aprovado, sobre as turmas dele."""

    politica_autorizacao = "professor aprovado (turmas dele)"

    def tem_permissao(self) -> bool:
        return redacoes.pode_ver_redacoes_recebidas(self.request.user)

    def formulario(self, *, escolhas=None, selecionadas=None):
        return FormularioDeFiltroDeNotas(
            self.request.GET,
            atividades=estatisticas.atividades_do_professor(self.request.user, selecionadas),
            turmas=escolhas,
        )

    def filtro(self, form, selecionadas) -> estatisticas.Filtro:
        """O recorte de um formulário já validado."""
        dados = form.cleaned_data
        return estatisticas.Filtro(
            turmas=selecionadas,
            atividade=int(dados["atividade"]) if dados.get("atividade") else None,
            de=dados.get("de"),
            ate=dados.get("ate"),
        )

    def contexto_do_painel(self, turmas, *, escolhas=None) -> dict:
        """Monta o formulário e as estatísticas. Filtro inválido mostra os erros e nenhum dado,
        em vez de números de um recorte que o professor não pediu."""
        selecionadas = [turma.pk for turma in turmas]
        form = self.formulario(escolhas=escolhas, selecionadas=selecionadas)
        contexto = {"form": form, "filtrado": bool(self.request.GET), "competencias": []}
        if not form.is_valid():
            return {**contexto, "invalido": True}
        return {
            **contexto,
            "invalido": False,
            **estatisticas.painel(self.request.user, self.filtro(form, selecionadas), turmas),
            "faixas_legenda": estatisticas.FAIXAS,
        }

    def post(self, request, *args, **kwargs):
        """Baixa a planilha do recorte que está no endereço (ADR 0056). É POST porque grava
        na auditoria e para outro site não conseguir disparar o download."""
        turmas, escolhas = self.turmas_do_recorte()
        selecionadas = [turma.pk for turma in turmas]
        form = self.formulario(escolhas=escolhas, selecionadas=selecionadas)
        if not form.is_valid():
            return redirect(request.get_full_path())  # a tela mostra os erros do filtro
        arquivo = planilha.exportar(request.user, self.filtro(form, selecionadas), turmas)
        if arquivo is None:
            messages.info(request, _("Não há nota para exportar com estes filtros."))
            return redirect(request.get_full_path())
        nome = f"escriba-notas-{timezone.localdate().isoformat()}.xlsx"
        resposta = HttpResponse(arquivo, content_type=planilha.TIPO_DE_CONTEUDO)
        resposta["Content-Disposition"] = f'attachment; filename="{nome}"'
        add_never_cache_headers(resposta)
        return resposta


class NotasGeralView(NotasMixin, TemplateView):
    """Todas as turmas do professor, com a comparação entre elas."""

    template_name = "correcao/notas_geral.html"

    @cached_property
    def todas_as_turmas(self) -> list:
        return list(contas.turmas_do_professor(self.request.user).order_by("nome", "pk"))

    def turmas_do_recorte(self) -> tuple[list, list]:
        """As turmas que entram no recorte e as opções do filtro."""
        todas = self.todas_as_turmas
        pedidas = self.request.GET.getlist("turmas")
        incluir_arquivadas = bool(self.request.GET.get("arquivadas"))
        visiveis = [t for t in todas if incluir_arquivadas or t.arquivada_em is None]
        # Turma escolhida à mão aparece mesmo arquivada; sem escolha, valem as visíveis.
        escolhidas = [t for t in todas if str(t.pk) in pedidas] or visiveis
        escolhas = [(t.pk, t.nome + (_(" (arquivada)") if t.arquivada_em else "")) for t in todas]
        return escolhidas, escolhas

    def get_context_data(self, **kwargs):
        turmas, escolhas = self.turmas_do_recorte()
        contexto = self.contexto_do_painel(turmas, escolhas=escolhas)
        return {
            **super().get_context_data(**kwargs),
            **contexto,
            "total_de_turmas": len(self.todas_as_turmas),
        }


class NotasDaTurmaView(NotasMixin, TemplateView):
    """Uma turma: as notas, a evolução e os alunos."""

    template_name = "correcao/notas_turma.html"

    @cached_property
    def turma(self):
        return get_object_or_404(
            contas.turmas_do_professor(self.request.user), pk=self.kwargs["pk"]
        )

    def turmas_do_recorte(self) -> tuple[list, None]:
        return [self.turma], None

    def get_context_data(self, **kwargs):
        contexto = self.contexto_do_painel([self.turma])
        return {**super().get_context_data(**kwargs), **contexto, "turma": self.turma}


class MinhaEvolucaoView(PoliticaMixin, TemplateView):
    """ADR 0045: o aluno acompanha a própria evolução, só com correções concluídas dele."""

    politica_autorizacao = "aluno (só as próprias correções concluídas)"
    template_name = "correcao/minha_evolucao.html"

    def tem_permissao(self) -> bool:
        return contas.e_aluno(self.request.user)

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            **estatisticas.evolucao_do_aluno(self.request.user),
        }


# ------------------------------------------------------------------ apoio
def _primeiro_erro(form) -> str:
    for erros in form.errors.values():
        return erros[0]
    return _("Confira os dados.")  # pragma: no cover


def _mensagem(erro) -> str:
    if isinstance(erro, forms.ValidationError):
        return erro.messages[0]
    return str(erro)
