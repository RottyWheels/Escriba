from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class AtividadesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "escriba.atividades"
    verbose_name = _("Atividades")
