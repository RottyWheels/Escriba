from allauth.account.decorators import secure_admin_login
from django.conf import settings
from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.urls import include, path
from django.views.generic import TemplateView

from escriba.contas.cadastro import cadastro
from escriba.nucleo import views as nucleo_views

# O login do /admin/ passa pelo mesmo fluxo do site, com MFA (ADR 0017).
admin.site.login = secure_admin_login(admin.site.login)

urlpatterns = [
    path("", nucleo_views.inicio, name="inicio"),
    path("healthz", nucleo_views.healthz, name="healthz"),
    path("admin/", admin.site.urls),
    # Antes do allauth: o cadastro começa pela escolha do perfil (RF01).
    path("contas/signup/", cadastro, name="account_signup"),
    path("contas/", include("allauth.urls")),
    path("", include("escriba.nucleo.urls")),
    path("", include("escriba.contas.urls")),
    path("", include("escriba.atividades.urls")),
    path("", include("escriba.redacoes.urls")),
    path("", include("escriba.correcao.urls")),
    path("", include("escriba.denuncias.urls")),
]

# Catálogo do design system Escriba, só em desenvolvimento.
if settings.DEBUG:
    urlpatterns += [
        path(
            "design/",
            login_not_required(TemplateView.as_view(template_name="design/catalogo.html")),
            name="design",
        ),
    ]
