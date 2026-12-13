from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class NucleoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "escriba.nucleo"
    verbose_name = _("Núcleo")
