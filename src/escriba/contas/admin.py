"""/admin/ do Django, só para o administrador e pelo mesmo login com MFA (ADR 0017).

Campus é editado aqui. Usuários e turmas aparecem só para consulta: aprovar
professor, trocar turma e excluir conta passam pelas telas próprias, que
gravam a auditoria.
"""

from allauth.mfa.admin import AuthenticatorAdmin
from allauth.mfa.models import Authenticator
from django.contrib import admin
from django.contrib.auth.models import Group
from django.utils.translation import gettext_lazy as _

from escriba.nucleo.servicos import TipoEvento, registrar_evento

from .models import Campus, Turma, Usuario

admin.site.site_header = _("Escriba · administração")
admin.site.site_title = "Escriba"

# Sem Group nem permissões por objeto: o perfil decide tudo (ADR 0018).
admin.site.unregister(Group)


class SomenteLeituraAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Campus)
class CampusAdmin(admin.ModelAdmin):
    list_display = ["nome", "criado_em"]
    search_fields = ["nome"]


@admin.register(Turma)
class TurmaAdmin(SomenteLeituraAdmin):
    list_display = ["nome", "campus", "professor", "codigo", "arquivada_em"]
    list_filter = ["campus", "arquivada_em"]
    search_fields = ["nome", "codigo"]


@admin.register(Usuario)
class UsuarioAdmin(SomenteLeituraAdmin):
    list_display = ["email", "nome", "perfil", "is_active", "professor_aprovado_em", "turma"]
    list_filter = ["perfil", "is_active"]
    search_fields = ["email", "nome", "matricula"]
    fields = [
        "email",
        "nome",
        "perfil",
        "matricula",
        "is_active",
        "professor_aprovado_em",
        "turma",
        "turma_aprovada_em",
        "aceitou_termos_em",
        "versao_termos",
        "last_login",
        "criado_em",
    ]


# O administrador só redefine o MFA de alguém depois de confirmar a pessoa por
# outro canal, e a redefinição é auditada (ADR 0017).
admin.site.unregister(Authenticator)


@admin.register(Authenticator)
class AutenticadorAuditadoAdmin(AuthenticatorAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def delete_model(self, request, obj):
        self._auditar(request, obj)
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for autenticador in queryset:
            self._auditar(request, autenticador)
        super().delete_queryset(request, queryset)

    @staticmethod
    def _auditar(request, autenticador):
        registrar_evento(
            TipoEvento.MFA_DESATIVADO,
            ator=request.user,
            alvo=autenticador.user,
            dados={"autenticador_id": autenticador.pk},
        )
