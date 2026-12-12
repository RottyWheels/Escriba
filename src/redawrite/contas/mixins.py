"""Mixins de autorização: a terceira camada (ADR 0017).

Cada view declara `politica_autorizacao` (descrição curta da regra), conferida
pelo teste que percorre o urlconf (ADR 0016). `tem_permissao()` chama as funções
de `politicas`; resposta não vira 403. Objetos são buscados sempre por
`visiveis_para(user)`, então objeto fora do escopo vira 404 antes.
"""

from django.core.exceptions import PermissionDenied

from . import politicas


class PoliticaMixin:
    politica_autorizacao = "autenticado"

    def tem_permissao(self) -> bool:
        return politicas.esta_ativo(self.request.user)

    def checar_objeto(self) -> None:
        """Checagem sobre o objeto da URL, depois do perfil: levanta Http404 (fora do
        escopo) ou PermissionDenied (ação proibida sobre objeto visível)."""

    def dispatch(self, request, *args, **kwargs):
        # Anônimo nem chega aqui: o LoginRequiredMiddleware manda para o login.
        if not self.tem_permissao():
            raise PermissionDenied
        self.checar_objeto()
        return super().dispatch(request, *args, **kwargs)


class AlunoMixin(PoliticaMixin):
    politica_autorizacao = "aluno"

    def tem_permissao(self) -> bool:
        return politicas.e_aluno(self.request.user)


class ProfessorMixin(PoliticaMixin):
    politica_autorizacao = "professor aprovado"

    def tem_permissao(self) -> bool:
        return politicas.pode_gerenciar_turmas(self.request.user)


class AdministradorMixin(PoliticaMixin):
    politica_autorizacao = "administrador"

    def tem_permissao(self) -> bool:
        return politicas.e_administrador(self.request.user)
