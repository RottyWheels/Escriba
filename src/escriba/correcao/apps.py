from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class CorrecaoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "escriba.correcao"
    verbose_name = _("Correção")
