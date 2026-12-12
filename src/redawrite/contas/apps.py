from django.apps import AppConfig


class ContasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "redawrite.contas"
    verbose_name = "Contas e turmas"

    def ready(self) -> None:
        from . import sinais  # noqa: F401  (liga os receptores de auditoria)
