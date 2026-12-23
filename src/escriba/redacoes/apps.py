"""Redações: envio e edição da redação, validação de prazo."""

from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class RedacoesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "escriba.redacoes"
    verbose_name = _("Redações")

    def ready(self) -> None:
        from escriba.nucleo.servicos import registrar_gancho_exclusao

        from . import painel  # noqa: F401  (registra o painel inicial)
        from .servicos import apagar_redacoes_do_aluno

        # A conta do aluno leva junto as redações e os PDFs (ADR 0018, LGPD).
        registrar_gancho_exclusao(apagar_redacoes_do_aluno)
