"""Trilha de auditoria no /admin/, só para leitura (é imutável no banco)."""

from django.contrib import admin

from .models import EventoAuditoria


@admin.register(EventoAuditoria)
class EventoAuditoriaAdmin(admin.ModelAdmin):
    list_display = ["criado_em", "tipo", "ator_id", "alvo_tipo", "alvo_id"]
    list_filter = ["tipo"]
    search_fields = ["=ator_id", "=alvo_id"]
    readonly_fields = ["tipo", "ator_id", "alvo_tipo", "alvo_id", "dados", "criado_em"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
