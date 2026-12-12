"""Views do módulo atividades. A regra fica em `politicas` e `servicos`; aqui só HTTP.

Ordem das checagens (ADR 0017): anônimo vai para o login (middleware); perfil
sem permissão recebe 403 (mixin); objeto fora do escopo `visiveis_para` recebe
404; ação proibida sobre um objeto visível recebe 403.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.functional import cached_property
from django.views.generic import FormView, ListView, TemplateView, View

from escriba.contas import servicos as contas
from escriba.contas.servicos import PoliticaMixin

from . import politicas, servicos
from .formularios import FormularioDeAtividade, FormularioDeTexto
from .models import Atividade, TextoMotivador
from .servicos import ErroDeRegra


class ProfessorMixin(PoliticaMixin):
    politica_autorizacao = "professor aprovado"

    def tem_permissao(self) -> bool:
        return politicas.pode_gerenciar_atividades(self.request.user)


# ------------------------------------------------------ textos motivadores
class TextoListaView(ProfessorMixin, ListView):
    """Banco pessoal de textos motivadores (RF34)."""

    template_name = "atividades/texto_lista.html"
    context_object_name = "textos"

    def get_queryset(self):
        return TextoMotivador.objects.filter(autor=self.request.user)


class TextoCriarView(ProfessorMixin, FormView):
    form_class = FormularioDeTexto
    template_name = "atividades/texto_form.html"

    def form_valid(self, form):
        try:
            texto = servicos.criar_texto(self.request.user, **form.cleaned_data)
        except ErroDeRegra as erro:
            form.add_error(None, str(erro))
            return self.form_invalid(form)
        messages.success(self.request, "Texto motivador salvo no seu banco.")
        return redirect("atividades:texto_detalhe", pk=texto.pk)


class TextoMixin(PoliticaMixin):
    """Busca o texto pelo escopo do usuário: fora dele dá 404."""

    @cached_property
    def texto(self) -> TextoMotivador:
        return get_object_or_404(
            TextoMotivador.objects.visiveis_para(self.request.user), pk=self.kwargs["pk"]
        )

    def checar_objeto(self) -> None:
        self.texto  # noqa: B018  (404 se o texto estiver fora do escopo)


class TextoDetalheView(ProfessorMixin, TextoMixin, TemplateView):
    template_name = "atividades/texto_detalhe.html"

    def get_context_data(self, **kwargs):
        user, texto = self.request.user, self.texto
        em_uso = texto.atividades.exists()
        return {
            **super().get_context_data(**kwargs),
            "texto": texto,
            "pode_editar": politicas.pode_editar_texto(
                user, texto, em_uso_iniciado=texto.em_uso_iniciado()
            ),
            "pode_excluir": politicas.pode_excluir_texto(user, texto, em_uso=em_uso),
            "atividades": Atividade.objects.visiveis_para(user).filter(textos=texto),
        }


class TextoEditarView(ProfessorMixin, TextoMixin, FormView):
    politica_autorizacao = "autor do texto, antes de uma atividade que o usa começar"
    form_class = FormularioDeTexto
    template_name = "atividades/texto_form.html"

    def checar_objeto(self) -> None:
        texto = self.texto
        if not politicas.pode_editar_texto(
            self.request.user, texto, em_uso_iniciado=texto.em_uso_iniciado()
        ):
            raise PermissionDenied

    def get_initial(self):
        texto = self.texto
        return {
            "titulo": texto.titulo,
            "texto": texto.texto,
            "imagem_descricao": texto.imagem_descricao or "",
        }

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "tem_imagem": self.texto.tem_imagem}

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "texto": self.texto}

    def form_valid(self, form):
        try:
            servicos.editar_texto(self.request.user, self.texto, **form.cleaned_data)
        except ErroDeRegra as erro:
            form.add_error(None, str(erro))
            return self.form_invalid(form)
        messages.success(self.request, "Texto motivador atualizado.")
        return redirect("atividades:texto_detalhe", pk=self.texto.pk)


class TextoDuplicarView(ProfessorMixin, TextoMixin, View):
    """Cópia editável no banco de quem duplica (ADR 0018, regra decidida 2). Só POST."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        copia = servicos.duplicar_texto(request.user, self.texto)
        messages.success(request, "Cópia criada no seu banco. Ela pode ser editada.")
        return redirect("atividades:texto_detalhe", pk=copia.pk)


class TextoExcluirView(ProfessorMixin, TextoMixin, TemplateView):
    """Confirmação (GET) e exclusão (POST) do texto que nenhuma atividade usa."""

    politica_autorizacao = "autor do texto, se nenhuma atividade o usa"
    template_name = "atividades/texto_excluir.html"

    def checar_objeto(self) -> None:
        texto = self.texto
        if not politicas.pode_excluir_texto(
            self.request.user, texto, em_uso=texto.atividades.exists()
        ):
            raise PermissionDenied

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "texto": self.texto}

    def post(self, request, *args, **kwargs):
        try:
            servicos.excluir_texto(request.user, self.texto)
        except ErroDeRegra as erro:
            messages.error(request, str(erro))
            return redirect("atividades:texto_detalhe", pk=self.texto.pk)
        messages.success(request, "Texto motivador excluído.")
        return redirect("atividades:texto_lista")


class TextoImagemView(TextoMixin, View):
    """Serve a imagem só a quem vê o texto (ADR 0017): professor dono ou da turma, e
    aluno aprovado depois do início da atividade. Nunca fica em cache compartilhado."""

    politica_autorizacao = "quem vê o texto (escopo visiveis_para)"
    http_method_names = ["get"]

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


class AtividadeFormMixin:
    form_class = FormularioDeAtividade
    template_name = "atividades/atividade_form.html"
    atividade = None

    def _iniciada(self) -> bool:
        return self.atividade is not None and not politicas.pode_mudar_turmas_e_inicio(
            self.atividade, timezone.now()
        )

    def get_form_kwargs(self):
        user = self.request.user
        turmas = (
            self.atividade.turmas.all()
            if self._iniciada()
            else contas.turmas_ativas_do_professor(user)
        )
        posicoes = {}
        if self.atividade is not None:
            posicoes = {
                texto.pk: posicao
                for posicao, texto in enumerate(self.atividade.textos_em_ordem(), 1)
            }
        return {
            **super().get_form_kwargs(),
            "turmas": turmas,
            "textos": TextoMotivador.objects.filter(autor=user),
            "posicoes": posicoes,
            "iniciada": self._iniciada(),
        }

    def _dados(self, form) -> dict:
        dados = {
            nome: form.cleaned_data[nome] for nome in ("tema", "inicio_em", "prazo_em", "turmas")
        }
        if self._iniciada():
            # Campos desabilitados: valem os da atividade (o formulário perde os
            # microssegundos do início, e o serviço veria isso como mudança).
            atividade = self.atividade
            dados.update(
                tema=atividade.tema, inicio_em=atividade.inicio_em, turmas=atividade.turmas.all()
            )
        return {**dados, "textos": form.textos_escolhidos()}


class AtividadeCriarView(ProfessorMixin, AtividadeFormMixin, FormView):
    """RF07 e RF11 (atalho “Criar atividade” no menu do professor)."""

    def form_valid(self, form):
        try:
            atividade = servicos.criar_atividade(self.request.user, **self._dados(form))
        except ErroDeRegra as erro:
            form.add_error(None, str(erro))
            return self.form_invalid(form)
        messages.success(self.request, "Atividade criada.")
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
        return {
            **super().get_context_data(**kwargs),
            "atividade": atividade,
            "textos": atividade.textos_em_ordem(),
            "turmas": atividade.turmas.all() if politicas.pode_gerenciar_atividades(user) else (),
            "pode_editar": politicas.pode_editar_atividade(user, atividade),
        }


class AtividadeEditarView(ProfessorMixin, AtividadeMixin, AtividadeFormMixin, FormView):
    """RF09 e RN13: só o autor edita."""

    politica_autorizacao = "autor da atividade"

    def checar_objeto(self) -> None:
        if not politicas.pode_editar_atividade(self.request.user, self.atividade):
            raise PermissionDenied

    def get_initial(self):
        atividade = self.atividade
        return {
            "tema": atividade.tema,
            "inicio_em": atividade.inicio_em,
            "prazo_em": atividade.prazo_em,
            "turmas": list(atividade.turmas.values_list("pk", flat=True)),
        }

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "atividade": self.atividade}

    def form_valid(self, form):
        try:
            servicos.editar_atividade(self.request.user, self.atividade, **self._dados(form))
        except ErroDeRegra as erro:
            form.add_error(None, str(erro))
            return self.form_invalid(form)
        messages.success(self.request, "Atividade atualizada.")
        return redirect("atividades:atividade_detalhe", pk=self.atividade.pk)


# ------------------------------------------------------------------ aluno
class MinhasAtividadesView(PoliticaMixin, TemplateView):
    """RF12 e RF13: abertas e encerradas da turma em que o aluno está aprovado. Aluno
    pendente ou recusado vê só o aviso, nenhuma atividade (RN04)."""

    politica_autorizacao = "aluno"
    template_name = "atividades/minhas_atividades.html"

    def tem_permissao(self) -> bool:
        return contas.e_aluno(self.request.user)

    def get_context_data(self, **kwargs):
        user = self.request.user
        agora = timezone.now()
        atividades = Atividade.objects.visiveis_para(user)
        return {
            **super().get_context_data(**kwargs),
            "aprovado": politicas.pode_ver_atividades_da_turma(user),
            "abertas": atividades.filter(prazo_em__gt=agora).order_by("prazo_em"),
            "encerradas": atividades.filter(prazo_em__lte=agora).order_by("-prazo_em"),
        }
