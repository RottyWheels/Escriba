from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class DenunciasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "escriba.denuncias"
    verbose_name = _("Denúncias")

    def ready(self) -> None:
        from . import servicos  # noqa: F401  (registra os contadores do painel)
