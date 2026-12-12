from allauth.account.decorators import secure_admin_login
from django.contrib import admin
from django.urls import include, path

from redawrite.nucleo import views as nucleo_views

# O login do /admin/ passa pelo mesmo fluxo do site, com MFA (ADR 0017).
admin.site.login = secure_admin_login(admin.site.login)

urlpatterns = [
    path("", nucleo_views.inicio, name="inicio"),
    path("healthz", nucleo_views.healthz, name="healthz"),
    path("admin/", admin.site.urls),
    path("contas/", include("allauth.urls")),
    path("", include("redawrite.contas.urls")),
]
