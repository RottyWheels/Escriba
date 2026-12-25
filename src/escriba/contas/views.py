"""Views do módulo contas. A regra fica em `politicas` e `servicos`; aqui só HTTP.

Ordem das checagens (ADR 0017): anônimo vai para o login (middleware); perfil
sem permissão recebe 403 (mixin); objeto fora do escopo `visiveis_para` recebe
404; ação proibida sobre um objeto visível recebe 403.
"""

from allauth.account.decorators import reauthentication_required
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from allauth.mfa.models import Authenticator
from allauth.mfa.utils import is_mfa_enabled
from django import forms
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_not_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.decorators import method_decorator
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET
from django.views.generic import (
    CreateView,
    DetailView,
    FormView,
    ListView,
    TemplateView,
    UpdateView,
    View,
)

from escriba.nucleo.paginacao import parametros_sem_pagina
from escriba.nucleo.servicos import consultar_indicadores, consultar_painel, ultimos_expurgos

from . import politicas, servicos, trilha
from .formularios import (
    FormularioDeAuditoria,
    FormularioDeCampus,
    FormularioDeCodigo,
    FormularioDeExclusao,
    FormularioDeFiltroDeTurmas,
    FormularioDeInclusaoEmTurma,
    FormularioDeTurma,
)
from .mixins import AdministradorMixin, AlunoMixin, PoliticaMixin, ProfessorMixin
from .models import Campus, Perfil, Turma, Usuario, VinculoTurma
from .servicos import VERSAO_TERMOS, ErroDeRegra


@login_not_required
@require_GET
def termos(request: HttpRequest) -> HttpResponse:
    """Termos de uso, públicos (ADR 0020)."""
    return render(request, "contas/termos.html", {"versao": VERSAO_TERMOS})


@login_not_required
@require_GET
def privacidade(request: HttpRequest) -> HttpResponse:
    """Política de privacidade, pública e em linguagem para adolescentes (ADR 0020)."""
    return render(request, "contas/privacidade.html", {"versao": VERSAO_TERMOS})


@login_not_required
@require_GET
def seguranca_e_riscos(request: HttpRequest) -> HttpResponse:
    """Resumo público da avaliação de riscos (ECA Digital, art. 8, I; ADR 0020)."""
    return render(request, "contas/seguranca_e_riscos.html", {"versao": VERSAO_TERMOS})


@method_decorator(login_not_required, name="dispatch")
class DescartarCadastroView(TemplateView):
    """Do link do aviso de matrícula em uso (ADR 0068): o GET só pergunta; o POST apaga."""

    template_name = "contas/descartar_cadastro.html"

    def get_context_data(self, **kwargs):
        cadastro = servicos.cadastro_para_descartar(self.kwargs["token"])
        return {**super().get_context_data(**kwargs), "vale": cadastro is not None}

    def post(self, request, *args, **kwargs):
        if not servicos.descartar_cadastro(kwargs["token"]):
            return self.get(request, *args, **kwargs)
        messages.success(request, _("Cadastro apagado. Você já pode criar a conta de novo."))
        return redirect("account_signup")


# Quantas redações corrigidas o gráfico do aluno mostra.
BARRAS_NO_PAINEL = 6
# O que dá para abrir no alto de cada painel; "?abrir=" volta ao mesmo lugar.
PENDENTES_POR_PAGINA = 25
BLOCOS_DO_PAINEL = {"redacoes", "pedidos", "encerrando", "professores", "vencidas", "perto"}


class PainelView(PoliticaMixin, TemplateView):
    """Página inicial de quem entrou; o conteúdo depende do perfil (ADR 0059)."""

    template_name = "contas/painel.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        user = self.request.user
        if politicas.e_professor_aprovado(user):
            contexto.update(self._do_professor(user))
        elif politicas.e_administrador(user):
            contexto.update(self._do_administrador(user))
        elif politicas.e_aluno(user):
            contexto.update(self._do_aluno(user))
        return contexto

    def _aberto(self, contagens: dict[str, int]) -> str:
        """O bloco que começa aberto: o pedido na URL ou o primeiro com pendência."""
        pedido = self.request.GET.get("abrir", "")
        if pedido in BLOCOS_DO_PAINEL and pedido in contagens:
            return pedido
        return next((nome for nome, n in contagens.items() if n), "")

    def _do_administrador(self, user) -> dict:
        fila = _professores_pendentes(user).order_by("criado_em", "pk")
        total_pendentes = fila.count()
        denuncias = consultar_indicadores("denuncias")
        contas = Usuario.objects.visiveis_para(user).filter(is_active=True)
        decisoes = total_pendentes + denuncias["vencidas"] + denuncias["perto_do_prazo"]
        sem_mfa = servicos.contas_sem_mfa()
        expurgos = ultimos_expurgos()
        return {
            "professores": fila[:PENDENTES_POR_PAGINA],
            "total_pendentes": total_pendentes,
            "denuncias": denuncias,
            "decisoes": decisoes,
            "aberto": self._aberto(
                {
                    "professores": total_pendentes,
                    "vencidas": denuncias["vencidas"],
                    "perto": denuncias["perto_do_prazo"],
                }
            ),
            "total_professores": contas.filter(perfil=Perfil.PROFESSOR).count(),
            "total_alunos": contas.filter(perfil=Perfil.ALUNO).count(),
            "total_turmas": Turma.objects.visiveis_para(user).ativas().count(),
            "total_campi": Campus.objects.visiveis_para(user).count(),
            "sem_mfa": sem_mfa,
            "total_sem_mfa": sum(sem_mfa.values()),
            "expurgos": expurgos,
            "expurgos_sem_registro": sum(e["executado_em"] is None for e in expurgos),
        }

    def _do_professor(self, user) -> dict:
        dados = consultar_painel("professor", user)
        turmas = list(
            Turma.objects.visiveis_para(user).ativas().select_related("campus").order_by("nome")
        )
        for turma in turmas:
            turma.entregas = dados["entregas"].get(turma.pk)
        pedidos = list(
            VinculoTurma.objects.pendentes()
            .filter(turma__professor=user)
            .select_related("aluno", "turma")
            .order_by("aluno__nome", "pk")
        )
        return {
            **dados,
            "turmas": turmas,
            "pedidos": pedidos,
            "aberto": self._aberto(
                {
                    "redacoes": dados["total_para_corrigir"],
                    "pedidos": len(pedidos),
                    "encerrando": len(dados["encerrando"]),
                }
            ),
        }

    def _do_aluno(self, user) -> dict:
        dados = consultar_painel("aluno", user)
        evolucao = consultar_painel("evolucao", user)
        barras = [] if evolucao["sem_dados"] else evolucao["redacoes"][-BARRAS_NO_PAINEL:]
        nomes = [] if evolucao["sem_dados"] else [c["rotulo"] for c in evolucao["competencias"]]
        for barra in barras:
            fraca = _mais_fraca(barra["competencias"])
            barra["topo"] = 100 - barra["percentual"]
            barra["por_competencia"] = [
                {"nome": nome, "nota": nota, "percentual": nota / 2, "mais_fraca": i == fraca}
                for i, (nome, nota) in enumerate(zip(nomes, barra["competencias"], strict=True))
            ]
        notas = {} if evolucao["sem_dados"] else {r["redacao_id"]: r for r in evolucao["redacoes"]}
        for redacao in dados["corrigidas"]:
            redacao.nota = notas.get(redacao.pk, {}).get("final")
        aba = next(
            (a for a in ("para_fazer", "em_correcao", "corrigidas") if dados[a]), "para_fazer"
        )
        return {
            **dados,
            "aba": aba,
            "barras": barras,
            # A turma só aparece depois de aprovada (ADR 0020): do pedido, só a contagem.
            "turmas": Turma.objects.visiveis_para(user).select_related("campus"),
            "pedidos_do_aluno": VinculoTurma.objects.pendentes().filter(aluno=user).count(),
            "formulario_turma": FormularioDeCodigo(),
        }


def _mais_fraca(notas: list[int]) -> int | None:
    """A posição da competência de menor nota; nula se todas forem iguais."""
    return None if len(set(notas)) == 1 else notas.index(min(notas))


# ------------------------------------------------------------- professor
class TurmaListaView(ProfessorMixin, ListView):
    template_name = "contas/turma_lista.html"
    context_object_name = "turmas"

    def get_queryset(self):
        return Turma.objects.visiveis_para(self.request.user).select_related("campus")


class TurmaCriarView(ProfessorMixin, CreateView):
    form_class = FormularioDeTurma
    template_name = "contas/turma_form.html"

    def get_form_kwargs(self):
        return {
            **super().get_form_kwargs(),
            "campi": Campus.objects.visiveis_para(self.request.user),
        }

    def form_valid(self, form):
        form.instance.professor = self.request.user
        messages.success(self.request, _("Turma criada. Passe o código de entrada aos alunos."))
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("contas:turma_detalhe", args=[self.object.pk])


class TurmaDoProfessorMixin(ProfessorMixin):
    """Busca a turma pelo escopo do professor: turma de outro professor dá 404."""

    @cached_property
    def turma(self) -> Turma:
        return get_object_or_404(
            Turma.objects.visiveis_para(self.request.user).select_related("campus"),
            pk=self.kwargs["pk"],
        )

    def get_object(self, queryset=None):
        return self.turma

    def checar_objeto(self) -> None:
        self.turma  # noqa: B018  (404 se a turma estiver fora do escopo)


class TurmaAlteravelMixin(TurmaDoProfessorMixin):
    """Editar, arquivar e excluir: só turma não arquivada; arquivada dá 403."""

    def checar_objeto(self) -> None:
        if not politicas.pode_alterar_turma(self.request.user, self.turma):
            raise PermissionDenied


class TurmaDetalheView(TurmaDoProfessorMixin, DetailView):
    template_name = "contas/turma_detalhe.html"
    context_object_name = "turma"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        # Só o vínculo com esta turma: o professor não vê as outras turmas do aluno.
        vinculos = (
            VinculoTurma.objects.filter(turma=self.turma)
            .select_related("aluno")
            .order_by("aluno__nome", "aluno_id")
        )
        contexto["pendentes"] = [v.aluno for v in vinculos if v.pendente]
        contexto["aprovados"] = [v.aluno for v in vinculos if not v.pendente]
        return contexto


class TurmaEditarView(TurmaAlteravelMixin, UpdateView):
    form_class = FormularioDeTurma
    template_name = "contas/turma_form.html"

    def get_form_kwargs(self):
        return {
            **super().get_form_kwargs(),
            "campi": Campus.objects.visiveis_para(self.request.user),
        }

    def form_valid(self, form):
        messages.success(self.request, _("Turma atualizada."))
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("contas:turma_detalhe", args=[self.turma.pk])


class TurmaAcaoView(TurmaAlteravelMixin, TemplateView):
    """Confirmação (GET) e execução (POST) de arquivar ou excluir a turma."""

    template_name = "contas/turma_confirmar.html"
    acao = ""  # "arquivar" ou "excluir", definido no urls.py

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "turma": self.turma, "acao": self.acao}

    def post(self, request, *args, **kwargs):
        try:
            if self.acao == "arquivar":
                servicos.arquivar_turma(request.user, self.turma)
                messages.success(request, _("Turma arquivada."))
                return redirect("contas:turma_detalhe", pk=self.turma.pk)
            servicos.excluir_turma(self.turma)
        except ErroDeRegra as erro:
            messages.error(request, str(erro))
            return redirect("contas:turma_detalhe", pk=self.turma.pk)
        messages.success(request, _("Turma excluída."))
        return redirect("contas:turma_lista")


class DecisaoDeEntradaView(TurmaDoProfessorMixin, View):
    """Aprovar, recusar ou remover um aluno da turma (ADR 0020). Só POST."""

    http_method_names = ["post"]
    acao = ""  # "aprovar", "recusar" ou "remover", definido no urls.py
    _SERVICOS = {
        "aprovar": (servicos.aprovar_entrada, _("Entrada aprovada.")),
        "recusar": (servicos.recusar_entrada, _("Entrada recusada.")),
        "remover": (servicos.remover_aluno, _("Aluno removido da turma.")),
    }

    def post(self, request, *args, **kwargs):
        aluno = get_object_or_404(
            Usuario.objects.visiveis_para(request.user).filter(vinculos__turma=self.turma),
            pk=kwargs["aluno_pk"],
        )
        servico, mensagem = self._SERVICOS[self.acao]
        try:
            servico(request.user, self.turma, aluno)
        except ErroDeRegra as erro:
            messages.error(request, str(erro))
        else:
            messages.success(request, mensagem)
        if request.POST.get("voltar") == "painel":
            return redirect(reverse("contas:painel") + "?abrir=pedidos")
        return redirect("contas:turma_detalhe", pk=self.turma.pk)


# ------------------------------------------------------------------ aluno
class PedirTurmaView(AlunoMixin, FormView):
    """O aluno pede entrada numa turma pelo código (ADR 0049)."""

    politica_autorizacao = "aluno"
    form_class = FormularioDeCodigo
    template_name = "contas/pedir_turma.html"
    success_url = reverse_lazy("contas:painel")

    def tem_permissao(self) -> bool:
        return politicas.pode_pedir_turma(self.request.user)

    def post(self, request, *args, **kwargs):
        # Limite por aluno (ACCOUNT_RATE_LIMITS["turma_codigo"], ADR 0030): o código tem
        # poucos caracteres e valeria tentar um por um.
        if not ratelimit.consume(request, action="turma_codigo", user=request.user):
            messages.error(request, _("Muitas tentativas seguidas. Tente de novo mais tarde."))
            return redirect("contas:pedir_turma")
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            servicos.pedir_entrada(self.request.user, form.cleaned_data["codigo"])
        except ErroDeRegra as erro:
            form.add_error("codigo", forms.ValidationError(erro.mensagem, code=erro.codigo))
            return self.form_invalid(form)
        messages.success(self.request, _("Pedido enviado. Aguarde a aprovação do professor."))
        return super().form_valid(form)


# ---------------------------------------------------------- administração
def _professores_pendentes(admin):
    """Só quem já confirmou o email do cadastro (ADR 0069). O cadastro com SIAPE repetido
    não se confirma e fica de fora (ADR 0068)."""
    confirmado = EmailAddress.objects.filter(
        user=OuterRef("pk"), email__iexact=OuterRef("email"), verified=True
    )
    return Usuario.objects.visiveis_para(admin).filter(
        Exists(confirmado),
        perfil=Perfil.PROFESSOR,
        is_active=True,
        professor_aprovado_em__isnull=True,
    )


class ProfessoresPendentesView(AdministradorMixin, ListView):
    template_name = "contas/professores_pendentes.html"
    context_object_name = "professores"
    paginate_by = PENDENTES_POR_PAGINA

    def get_queryset(self):
        return _professores_pendentes(self.request.user).order_by("criado_em", "pk")


class DecisaoDeProfessorView(AdministradorMixin, View):
    """Aprovar ou recusar um professor pendente (RN15). Só POST."""

    http_method_names = ["post"]
    acao = ""  # "aprovar" ou "recusar", definido no urls.py

    def post(self, request, *args, **kwargs):
        professor = get_object_or_404(
            Usuario.objects.visiveis_para(request.user).filter(perfil=Perfil.PROFESSOR),
            pk=kwargs["pk"],
        )
        try:
            if self.acao == "aprovar":
                servicos.aprovar_professor(request.user, professor)
                messages.success(
                    request, _("%(nome)s foi aprovado como professor.") % {"nome": professor.nome}
                )
            else:
                servicos.recusar_professor(request.user, professor)
                messages.success(
                    request, _("O cadastro de %(nome)s foi recusado.") % {"nome": professor.nome}
                )
        except ErroDeRegra as erro:
            messages.error(request, str(erro))
        if request.POST.get("voltar") == "painel":
            return redirect(reverse("contas:painel") + "?abrir=professores")
        return redirect("contas:professores_pendentes")


def _vinculos_com_turma():
    return Prefetch(
        "vinculos",
        queryset=VinculoTurma.objects.select_related("turma__campus", "turma__professor"),
    )


class AlunosView(AdministradorMixin, ListView):
    template_name = "contas/alunos.html"
    context_object_name = "alunos"
    paginate_by = 50

    def get_queryset(self):
        alunos = (
            Usuario.objects.visiveis_para(self.request.user)
            .filter(perfil=Perfil.ALUNO)
            .prefetch_related(_vinculos_com_turma())
            .order_by("nome", "id")
        )
        busca = self.request.GET.get("q", "").strip()
        if busca:
            alunos = alunos.filter(
                Q(nome__icontains=busca) | Q(email__icontains=busca) | Q(matricula__iexact=busca)
            )
        return alunos

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "busca": self.request.GET.get("q", "")}


class ConsultaDeUsuariosMixin(AdministradorMixin):
    """Telas só de consulta do administrador. Nada de redação, atividade ou texto
    motivador: o administrador não vê esse conteúdo (ADR 0017, 0018 e 0048)."""

    def tem_permissao(self) -> bool:
        return politicas.pode_consultar_usuarios(self.request.user)


class ProfessoresView(ConsultaDeUsuariosMixin, ListView):
    template_name = "contas/professor_lista.html"
    context_object_name = "professores"
    paginate_by = 50

    def get_queryset(self):
        # A conta anonimizada não tem mais cadastro para consultar.
        professores = (
            Usuario.objects.visiveis_para(self.request.user)
            .filter(perfil=Perfil.PROFESSOR)
            .exclude(email__endswith="@anonimo.invalid")
            .annotate(
                turmas_ativas=Count(
                    "turmas_lecionadas", filter=Q(turmas_lecionadas__arquivada_em__isnull=True)
                )
            )
            .order_by("nome", "id")
        )
        busca = self.request.GET.get("q", "").strip()
        if busca:
            professores = professores.filter(
                Q(nome__icontains=busca) | Q(email__icontains=busca) | Q(matricula__iexact=busca)
            )
        return professores

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "busca": self.request.GET.get("q", ""),
            "parametros": parametros_sem_pagina(self.request),
        }


def _turmas_com_total_de_alunos(turmas):
    return turmas.select_related("campus", "professor").annotate(
        total_alunos=Count("vinculos", filter=Q(vinculos__aprovada_em__isnull=False))
    )


class TurmasDoAdminView(ConsultaDeUsuariosMixin, ListView):
    template_name = "contas/turmas_do_admin.html"
    context_object_name = "turmas"
    paginate_by = 50

    @cached_property
    def filtro(self) -> FormularioDeFiltroDeTurmas:
        return FormularioDeFiltroDeTurmas(
            self.request.GET,
            campi=Campus.objects.visiveis_para(self.request.user),
            label_suffix="",
        )

    def get_queryset(self):
        turmas = _turmas_com_total_de_alunos(Turma.objects.visiveis_para(self.request.user))
        # Filtro inválido (um campus que não existe) não mostra a lista inteira.
        if not self.filtro.is_valid():
            return turmas.none()
        if campus := self.filtro.cleaned_data["campus"]:
            turmas = turmas.filter(campus=campus)
        situacao = self.filtro.cleaned_data["situacao"] or FormularioDeFiltroDeTurmas.ATIVAS
        if situacao != FormularioDeFiltroDeTurmas.TODAS:
            arquivadas = situacao == FormularioDeFiltroDeTurmas.ARQUIVADAS
            turmas = turmas.filter(arquivada_em__isnull=not arquivadas)
        return turmas.order_by("nome", "id")

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "filtro": self.filtro,
            "parametros": parametros_sem_pagina(self.request),
        }


class ContaView(ConsultaDeUsuariosMixin, DetailView):
    """O cadastro de uma conta, com os atalhos para as ações que já existem."""

    template_name = "contas/conta_detalhe.html"
    context_object_name = "conta"

    @cached_property
    def conta(self) -> Usuario:
        return get_object_or_404(
            Usuario.objects.visiveis_para(self.request.user).prefetch_related(
                _vinculos_com_turma()
            ),
            pk=self.kwargs["pk"],
        )

    def checar_objeto(self) -> None:
        self.conta  # noqa: B018  (404 se não existir)

    def get_object(self, queryset=None):
        return self.conta

    def get_context_data(self, **kwargs):
        user, conta = self.request.user, self.conta
        contexto = super().get_context_data(**kwargs)
        trilha.registrar_consulta_de_conta(user, conta)
        contexto["excluida"] = conta.email.endswith("@anonimo.invalid")
        contexto["bloqueio"] = servicos.bloqueio_vigente(conta)
        contexto["mfa_ativo"] = is_mfa_enabled(conta, types=[Authenticator.Type.TOTP])
        contexto["pode_decidir"] = politicas.pode_decidir_professor(user, conta)
        contexto["pode_gerenciar_turmas"] = politicas.pode_gerenciar_turmas_de_aluno(user, conta)
        contexto["pode_atender"] = politicas.pode_atender_pedido(user, conta)
        tem_mfa = Authenticator.objects.filter(user=conta).exists()
        contexto["pode_redefinir_mfa"] = tem_mfa and politicas.pode_redefinir_mfa(user, conta)
        contexto["email_verificado"] = servicos.email_verificado(conta)
        contexto["pode_verificar_email"] = (
            not contexto["email_verificado"]
            and not contexto["excluida"]
            and politicas.pode_verificar_email(user, conta)
        )
        if conta.perfil == Perfil.PROFESSOR:
            contexto["turmas"] = _turmas_com_total_de_alunos(
                Turma.objects.visiveis_para(user).filter(professor=conta)
            ).order_by("nome", "id")
        return contexto


@method_decorator(reauthentication_required, name="get")
@method_decorator(reauthentication_required, name="post")
class RedefinirMFAView(AdministradorMixin, TemplateView):
    """Confirmação (GET) e redefinição (POST) do MFA de outra conta, com
    reautenticação do administrador (ADR 0017 e 0048)."""

    politica_autorizacao = "administrador, sobre outra conta, depois de reautenticar"
    template_name = "contas/redefinir_mfa_confirmar.html"

    @cached_property
    def conta(self) -> Usuario:
        return get_object_or_404(
            Usuario.objects.visiveis_para(self.request.user), pk=self.kwargs["pk"]
        )

    def checar_objeto(self) -> None:
        if not politicas.pode_redefinir_mfa(self.request.user, self.conta):
            raise PermissionDenied

    def get_context_data(self, **kwargs):
        trilha.registrar_consulta_de_conta(self.request.user, self.conta)
        return {**super().get_context_data(**kwargs), "conta": self.conta}

    def post(self, request, *args, **kwargs):
        try:
            servicos.redefinir_mfa(request.user, self.conta)
        except ErroDeRegra as erro:
            messages.error(request, str(erro))
        else:
            messages.success(
                request,
                _("Verificação em duas etapas redefinida. As sessões da conta foram encerradas."),
            )
        return redirect("contas:conta_detalhe", pk=self.conta.pk)


@method_decorator(reauthentication_required, name="get")
@method_decorator(reauthentication_required, name="post")
class VerificarEmailView(AdministradorMixin, TemplateView):
    """Confirmação (GET) e marcação (POST) do email de outra conta como verificado,
    com reautenticação do administrador (ADR 0048)."""

    politica_autorizacao = "administrador, sobre outra conta ativa, depois de reautenticar"
    template_name = "contas/verificar_email_confirmar.html"

    @cached_property
    def conta(self) -> Usuario:
        return get_object_or_404(
            Usuario.objects.visiveis_para(self.request.user), pk=self.kwargs["pk"]
        )

    def checar_objeto(self) -> None:
        if not politicas.pode_verificar_email(self.request.user, self.conta):
            raise PermissionDenied

    def get_context_data(self, **kwargs):
        trilha.registrar_consulta_de_conta(self.request.user, self.conta)
        return {**super().get_context_data(**kwargs), "conta": self.conta}

    def post(self, request, *args, **kwargs):
        try:
            servicos.verificar_email(request.user, self.conta)
        except ErroDeRegra as erro:
            messages.error(request, str(erro))
        else:
            messages.success(request, _("Email marcado como verificado."))
        return redirect("contas:conta_detalhe", pk=self.conta.pk)


class SituacaoView(AdministradorMixin, TemplateView):
    """Contadores do sistema, sem dados pessoais (ADR 0048)."""

    template_name = "contas/situacao.html"

    def tem_permissao(self) -> bool:
        return politicas.pode_ver_situacao(self.request.user)

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "professores_pendentes": _professores_pendentes(self.request.user).count(),
            "denuncias": consultar_indicadores("denuncias"),
            "sem_mfa": servicos.contas_sem_mfa(),
            "expurgos": ultimos_expurgos(),
        }


SESSAO_AUDITORIA_ABERTA = "auditoria_aberta"


class AuditoriaView(AdministradorMixin, ListView):
    """A trilha de auditoria, só para leitura (ADR 0048)."""

    template_name = "contas/auditoria.html"
    paginate_by = 50

    def tem_permissao(self) -> bool:
        return politicas.pode_consultar_auditoria(self.request.user)

    @cached_property
    def filtro(self) -> FormularioDeAuditoria:
        return FormularioDeAuditoria(self.request.GET, label_suffix="")

    def get_queryset(self):
        # Filtro inválido (uma data que não existe) não mostra a trilha inteira.
        if not self.filtro.is_valid():
            return []
        return trilha.filtrar(self.request.user, **self.filtro.cleaned_data)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["filtro"] = self.filtro
        contexto["linhas"] = trilha.apresentar(self.request.user, contexto["object_list"])
        contexto["parametros"] = parametros_sem_pagina(self.request)
        # Depois de montar as linhas, para a consulta atual não aparecer nela mesma.
        self._registrar_abertura()
        return contexto

    def _registrar_abertura(self) -> None:
        """Só a abertura da tela vai para a trilha: filtrar e mudar de página, não.

        A URL sem parâmetros é uma abertura. Com parâmetros, só conta se a sessão ainda
        não tiver registro, para um link direto a um filtro não passar sem rastro.
        """
        if not self.request.GET or not self.request.session.get(SESSAO_AUDITORIA_ABERTA):
            trilha.registrar_consulta(self.request.user)
            self.request.session[SESSAO_AUDITORIA_ABERTA] = True


class CampusListaView(AdministradorMixin, ListView):
    template_name = "contas/campus_lista.html"
    context_object_name = "campi"

    def get_queryset(self):
        return Campus.objects.visiveis_para(self.request.user).annotate(
            total_turmas=Count("turmas")
        )


class CampusFormMixin(AdministradorMixin):
    form_class = FormularioDeCampus
    template_name = "contas/campus_form.html"
    success_url = reverse_lazy("contas:campus_lista")

    def form_valid(self, form):
        try:
            self.salvar(form)
        except ErroDeRegra as erro:
            form.add_error("nome", forms.ValidationError(erro.mensagem, code=erro.codigo))
            return self.form_invalid(form)
        return redirect(self.success_url)


class CampusCriarView(CampusFormMixin, FormView):
    def salvar(self, form):
        servicos.criar_campus(self.request.user, form.cleaned_data["nome"])
        messages.success(self.request, _("Campus criado."))


class CampusDoAdminMixin(CampusFormMixin):
    @cached_property
    def campus(self) -> Campus:
        return get_object_or_404(
            Campus.objects.visiveis_para(self.request.user), pk=self.kwargs["pk"]
        )

    def checar_objeto(self) -> None:
        self.campus  # noqa: B018  (404 se não existir)


class CampusEditarView(CampusDoAdminMixin, UpdateView):
    def get_object(self, queryset=None):
        return self.campus

    def salvar(self, form):
        servicos.renomear_campus(self.request.user, self.campus, form.cleaned_data["nome"])
        messages.success(self.request, _("Campus renomeado."))


class CampusExcluirView(CampusDoAdminMixin, TemplateView):
    """Confirmação (GET) e exclusão (POST) do campus."""

    template_name = "contas/campus_confirmar.html"

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "campus": self.campus,
            "total_turmas": self.campus.turmas.count(),
        }

    def post(self, request, *args, **kwargs):
        try:
            servicos.excluir_campus(request.user, self.campus)
        except ErroDeRegra as erro:
            messages.error(request, str(erro))
        else:
            messages.success(request, _("Campus excluído."))
        return redirect("contas:campus_lista")


class AlunoDoAdminMixin(AdministradorMixin):
    """O aluno cujas turmas o administrador gerencia (ADR 0049); outro perfil dá 404."""

    @cached_property
    def aluno(self) -> Usuario:
        return get_object_or_404(
            Usuario.objects.visiveis_para(self.request.user)
            .filter(perfil=Perfil.ALUNO)
            .prefetch_related(_vinculos_com_turma()),
            pk=self.kwargs["pk"],
        )

    def checar_objeto(self) -> None:
        self.aluno  # noqa: B018  (404 se não for aluno)


class TurmasDoAlunoView(AlunoDoAdminMixin, FormView):
    """As turmas de um aluno, com a inclusão em mais uma."""

    form_class = FormularioDeInclusaoEmTurma
    template_name = "contas/aluno_turmas.html"

    def get_success_url(self):
        return reverse("contas:aluno_turmas", args=[self.aluno.pk])

    def get_form_kwargs(self):
        turmas = (
            Turma.objects.visiveis_para(self.request.user)
            .ativas()
            .exclude(pk__in=VinculoTurma.objects.filter(aluno=self.aluno).values("turma_id"))
            .select_related("campus", "professor")
        )
        return {**super().get_form_kwargs(), "turmas": turmas}

    def get_context_data(self, **kwargs):
        trilha.registrar_consulta_de_conta(self.request.user, self.aluno)
        return {**super().get_context_data(**kwargs), "aluno": self.aluno}

    def form_valid(self, form):
        try:
            servicos.incluir_aluno_na_turma(
                self.request.user, self.aluno, form.cleaned_data["turma"]
            )
        except ErroDeRegra as erro:
            form.add_error("turma", forms.ValidationError(erro.mensagem, code=erro.codigo))
            return self.form_invalid(form)
        messages.success(self.request, _("Aluno incluído. A entrada aguarda o professor da turma."))
        return super().form_valid(form)


class RetirarDaTurmaView(AlunoDoAdminMixin, View):
    """Tira o aluno de uma turma. Só POST."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        turma = get_object_or_404(Turma.objects.visiveis_para(request.user), pk=kwargs["turma_pk"])
        try:
            servicos.retirar_aluno_da_turma(request.user, self.aluno, turma)
        except ErroDeRegra as erro:
            messages.error(request, str(erro))
        else:
            messages.success(request, _("Aluno removido da turma."))
        return redirect("contas:aluno_turmas", pk=self.aluno.pk)


# ------------------------------------------------------------------ conta
@method_decorator(reauthentication_required, name="get")
@method_decorator(reauthentication_required, name="post")
class ExcluirContaView(PoliticaMixin, FormView):
    """Exclusão da própria conta, com reautenticação (ADR 0017 e 0018, LGPD)."""

    politica_autorizacao = "aluno ou professor, depois de reautenticar"
    form_class = FormularioDeExclusao
    template_name = "contas/excluir_conta.html"

    def tem_permissao(self) -> bool:
        return politicas.pode_excluir_a_propria_conta(self.request.user)

    def form_valid(self, form):
        servicos.excluir_conta(self.request.user)
        logout(self.request)
        messages.success(self.request, _("Sua conta foi excluída."))
        return redirect("inicio")
