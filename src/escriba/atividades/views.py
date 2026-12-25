"""Views do módulo atividades. A regra fica em `politicas` e `servicos`; aqui só HTTP.

Ordem das checagens (ADR 0017): anônimo vai para o login (middleware); perfil
sem permissão recebe 403 (mixin); objeto fora do escopo `visiveis_para` recebe
404; ação proibida sobre um objeto visível recebe 403.
"""

from collections import Counter

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.views.generic import FormView, ListView, TemplateView, View

from escriba.contas import servicos as contas
from escriba.contas.servicos import PoliticaMixin

from . import politicas, servicos
from .formularios import ConjuntoDeTextos, FormularioDeAtividade
from .models import Atividade, TextoMotivador
from .servicos import Categoria, ErroDeRegra

TEMAS_POR_GRUPO = 60


def _e_numero(valor) -> bool:
    """Só algarismos de 0 a 9: `isdigit` sozinho aceita "²", que `int` recusa."""
    texto = str(valor or "")
    return texto.isascii() and texto.isdigit()


class ProfessorMixin(PoliticaMixin):
    politica_autorizacao = "professor aprovado"

    def tem_permissao(self) -> bool:
        return politicas.pode_gerenciar_atividades(self.request.user)


# ------------------------------------------------------ textos motivadores
class TextoImagemView(PoliticaMixin, View):
    """Serve a imagem só a quem vê o texto (ADR 0017 e 0071): professor aprovado (o dele,
    o da turma ou o de atividade já aberta) e aluno aprovado depois do início da
    atividade. Nunca fica em cache compartilhado."""

    politica_autorizacao = "quem vê o texto (escopo visiveis_para)"
    http_method_names = ["get"]

    @cached_property
    def texto(self) -> TextoMotivador:
        return get_object_or_404(
            TextoMotivador.objects.visiveis_para(self.request.user), pk=self.kwargs["pk"]
        )

    def checar_objeto(self) -> None:
        self.texto  # noqa: B018  (404 se o texto estiver fora do escopo)

    def get(self, request, *args, **kwargs):
        texto = self.texto
        if not texto.tem_imagem:
            raise PermissionDenied
        extensao = texto.imagem_nome.rsplit(".", 1)[-1]
        resposta = FileResponse(
            servicos.abrir_imagem(texto),
            content_type=texto.imagem_tipo,
            filename=f"imagem.{extensao}",
        )
        resposta["X-Content-Type-Options"] = "nosniff"
        resposta["Cache-Control"] = "private, no-store"
        resposta["Content-Disposition"] = f'inline; filename="imagem.{extensao}"'
        return resposta


# ---------------------------------------------------------------- atividades
class AtividadeListaView(ProfessorMixin, ListView):
    """Atividades criadas pelo professor e as das turmas dele (RF10)."""

    template_name = "atividades/atividade_lista.html"
    context_object_name = "atividades"

    def get_queryset(self):
        return Atividade.objects.visiveis_para(self.request.user).prefetch_related("turmas")


SEM_CATEGORIA = "sem-categoria"


def _nome_da_categoria(chave: str) -> str:
    return _("Sem temática") if chave == SEM_CATEGORIA else Categoria(chave).label


class AtividadeCriarView(ProfessorMixin, TemplateView):
    """Primeiro passo de uma atividade nova: escolher a temática (RF07 e RF11)."""

    template_name = "atividades/atividade_tematica.html"

    def get_context_data(self, **kwargs):
        contagem = Counter(
            tema.atividade.categoria or SEM_CATEGORIA
            for tema in servicos.temas_do_professor(self.request.user)
        )
        chaves = [*Categoria.values]
        if contagem[SEM_CATEGORIA]:
            chaves.append(SEM_CATEGORIA)
        return {
            **super().get_context_data(**kwargs),
            "tematicas": [
                {"chave": chave, "nome": _nome_da_categoria(chave), "temas": contagem[chave]}
                for chave in chaves
            ],
        }


class TemaListaView(ProfessorMixin, TemplateView):
    """Segundo passo: os temas da temática, os seus e os de outros professores."""

    template_name = "atividades/tema_lista.html"

    def get_context_data(self, **kwargs):
        chave = self.kwargs["categoria"]
        if chave != SEM_CATEGORIA and chave not in Categoria.values:
            raise Http404
        busca = self.request.GET.get("q", "").strip()[:100]
        termo = busca.casefold()

        def combina(tema) -> bool:
            partes = [tema.atividade.tema]
            for texto in tema.textos:
                partes += [texto.titulo, texto.texto]
            return not termo or any(termo in parte.casefold() for parte in partes)

        temas = [
            tema
            for tema in servicos.temas_do_professor(self.request.user)
            if (tema.atividade.categoria or SEM_CATEGORIA) == chave and combina(tema)
        ]
        grupos = [
            (_("Seus temas"), [tema for tema in temas if tema.proprio]),
            (_("Temas de outros professores"), [tema for tema in temas if not tema.proprio]),
        ]
        return {
            **super().get_context_data(**kwargs),
            "chave": chave,
            "categoria": "" if chave == SEM_CATEGORIA else chave,
            "nome": _nome_da_categoria(chave),
            "busca": busca,
            "grupos": [
                {
                    "titulo": titulo,
                    "temas": lista[:TEMAS_POR_GRUPO],
                    "cortados": len(lista) > TEMAS_POR_GRUPO,
                }
                for titulo, lista in grupos
                if lista
            ],
        }


class AtividadeFormMixin:
    """A atividade e os textos dela num formulário só."""

    form_class = FormularioDeAtividade
    template_name = "atividades/atividade_form.html"
    atividade = None

    def _iniciada(self) -> bool:
        return self.atividade is not None and not politicas.pode_mudar_turmas_e_inicio(
            self.atividade, timezone.now()
        )

    def textos_iniciais(self) -> list:
        return [None]  # um bloco em branco

    def get_form_kwargs(self):
        turmas = (
            self.atividade.turmas.all()
            if self._iniciada()
            else contas.turmas_ativas_do_professor(self.request.user)
        )
        return {
            **super().get_form_kwargs(),
            "turmas": turmas,
            "iniciada": self._iniciada(),
            "sem_categoria": self.atividade is not None and not self.atividade.categoria,
        }

    @cached_property
    def textos(self):
        if self.request.method == "POST":
            return ConjuntoDeTextos(self.request.POST, self.request.FILES, prefix="textos")
        iniciais = [
            {}
            if texto is None
            else {
                "origem": texto.pk,
                "titulo": texto.titulo,
                "texto": texto.texto,
                "imagem_descricao": texto.imagem_descricao or "",
            }
            for texto in self.textos_iniciais()
        ]
        return ConjuntoDeTextos(initial=iniciais, prefix="textos")

    def post(self, request, *args, **kwargs):
        form = self.get_form()
        validos = [form.is_valid(), self.textos.is_valid()]
        return self.form_valid(form) if all(validos) else self.form_invalid(form)

    def _blocos(self) -> list:
        """Cada bloco com o texto gravado de que partiu, para mostrar a imagem atual."""
        visiveis = TextoMotivador.objects.visiveis_para(self.request.user)
        ids = [bloco["origem"].value() for bloco in self.textos]
        gravados = {
            str(texto.pk): texto
            for texto in visiveis.filter(pk__in=[i for i in ids if _e_numero(i)])
        }
        return [
            (bloco, gravados.get(str(valor))) for bloco, valor in zip(self.textos, ids, strict=True)
        ]

    def get_context_data(self, **kwargs):
        user = self.request.user
        contexto = super().get_context_data(**kwargs)
        form = contexto["form"]
        alunos = contas.alunos_por_turma(user)
        marcadas = {str(valor) for valor in (form["turmas"].value() or [])}
        return {
            **contexto,
            "textos": self.textos,
            "blocos": self._blocos(),
            "turmas": [
                {
                    "turma": turma,
                    "alunos": alunos.get(turma.pk),
                    "marcada": str(turma.pk) in marcadas,
                }
                for turma in form.fields["turmas"].queryset
            ],
            "iniciada": self._iniciada(),
        }

    def _dados(self, form) -> dict:
        dados = {
            nome: form.cleaned_data[nome] for nome in ("categoria", "tema", "prazo_em", "turmas")
        }
        if self._iniciada():
            # Campos desabilitados: valem os da atividade (o formulário perde os
            # microssegundos do início, e o serviço veria isso como mudança).
            atividade = self.atividade
            dados.update(
                tema=atividade.tema,
                inicio_em=atividade.inicio_em,
                turmas=atividade.turmas.all(),
            )
        else:
            dados["inicio_em"] = form.inicio_escolhido()
        return {**dados, "textos": self.textos.textos_escolhidos()}


class AtividadeEscreverView(ProfessorMixin, AtividadeFormMixin, FormView):
    """Terceiro passo: tema e textos (novos ou copiados), turmas e prazo."""

    @cached_property
    def origem(self):
        """O tema que está sendo copiado (`?de=`), se houver. Fora do alcance, 404."""
        de = self.request.GET.get("de", "")
        if not de:
            return None
        tema = servicos.tema_para_copiar(self.request.user, int(de)) if _e_numero(de) else None
        if tema is None:
            raise Http404
        return tema

    def textos_iniciais(self) -> list:
        return self.origem.textos if self.origem else [None]

    def get_initial(self):
        categoria = self.request.GET.get("categoria", "")
        inicial = {"categoria": categoria if categoria in Categoria.values else ""}
        if self.origem:
            atividade = self.origem.atividade
            inicial["tema"] = atividade.tema
            inicial["categoria"] = atividade.categoria or inicial["categoria"]
        return inicial

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        categoria = contexto["form"]["categoria"].value() or SEM_CATEGORIA
        if categoria != SEM_CATEGORIA and categoria not in Categoria.values:
            categoria = SEM_CATEGORIA
        return {**contexto, "origem": self.origem, "chave": categoria}

    def form_valid(self, form):
        try:
            atividade = servicos.criar_atividade(self.request.user, **self._dados(form))
        except ErroDeRegra as erro:
            form.add_error(None, forms.ValidationError(erro.mensagem, code=erro.codigo))
            return self.form_invalid(form)
        messages.success(self.request, _("Atividade criada."))
        return redirect("atividades:atividade_detalhe", pk=atividade.pk)


class AtividadeMixin(PoliticaMixin):
    """Busca a atividade pelo escopo do usuário: fora dele dá 404."""

    @cached_property
    def atividade(self) -> Atividade:
        return get_object_or_404(
            Atividade.objects.visiveis_para(self.request.user), pk=self.kwargs["pk"]
        )

    def checar_objeto(self) -> None:
        self.atividade  # noqa: B018  (404 se a atividade estiver fora do escopo)


class AtividadeDetalheView(AtividadeMixin, TemplateView):
    """Professor da atividade ou da turma, e aluno aprovado depois do início (RF14)."""

    politica_autorizacao = "professor aprovado ou aluno aprovado na turma"
    template_name = "atividades/atividade_detalhe.html"

    def tem_permissao(self) -> bool:
        user = self.request.user
        return politicas.pode_gerenciar_atividades(user) or politicas.pode_ver_atividades_da_turma(
            user
        )

    def get_context_data(self, **kwargs):
        user, atividade = self.request.user, self.atividade
        prazo = servicos.prazo_do_aluno(atividade, user.pk)
        return {
            **super().get_context_data(**kwargs),
            "atividade": atividade,
            "textos": atividade.textos_em_ordem(),
            "turmas": atividade.turmas.all() if politicas.pode_gerenciar_atividades(user) else (),
            "pode_editar": politicas.pode_editar_atividade(user, atividade),
            "pode_estender": politicas.pode_gerenciar_atividades(user),
            "prazo": prazo,
            "prazo_estendido": prazo > atividade.prazo_em,
            "situacao": atividade.situacao(prazo=prazo),
        }


class AtividadeEditarView(ProfessorMixin, AtividadeMixin, AtividadeFormMixin, FormView):
    """RF09 e RN13: só o autor edita."""

    politica_autorizacao = "autor da atividade"

    def checar_objeto(self) -> None:
        if not politicas.pode_editar_atividade(self.request.user, self.atividade):
            raise PermissionDenied

    def textos_iniciais(self) -> list:
        return list(self.atividade.textos_em_ordem())

    def get_initial(self):
        atividade = self.atividade
        return {
            "categoria": atividade.categoria,
            "tema": atividade.tema,
            "abre": FormularioDeAtividade.AGENDAR,
            "inicio_em": timezone.localtime(atividade.inicio_em),
            "prazo_em": timezone.localtime(atividade.prazo_em),
            "turmas": list(atividade.turmas.values_list("pk", flat=True)),
        }

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "atividade": self.atividade}

    def form_valid(self, form):
        try:
            servicos.editar_atividade(self.request.user, self.atividade, **self._dados(form))
        except ErroDeRegra as erro:
            form.add_error(None, forms.ValidationError(erro.mensagem, code=erro.codigo))
            return self.form_invalid(form)
        messages.success(self.request, _("Atividade atualizada."))
        return redirect("atividades:atividade_detalhe", pk=self.atividade.pk)
