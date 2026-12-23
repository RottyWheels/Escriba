from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class CorrecaoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "escriba.correcao"
    verbose_name = _("Correção")

    def ready(self) -> None:
        from escriba.nucleo.servicos import registrar_painel

        from .estatisticas import evolucao_do_aluno

        # A evolução no painel do aluno (ADR 0059).
        registrar_painel("evolucao")(evolucao_do_aluno)
