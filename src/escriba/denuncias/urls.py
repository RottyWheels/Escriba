from django.contrib.auth.decorators import login_not_required
from django.urls import path

from . import atendimento, views

app_name = "denuncias"

urlpatterns = [
    path("denuncias/nova/", login_not_required(views.NovaDenunciaView.as_view()), name="nova"),
    path("denuncias/", views.MinhasDenunciasView.as_view(), name="minhas"),
    path("denuncias/<int:pk>/", views.DenunciaDetalheView.as_view(), name="detalhe"),
    path("administracao/denuncias/", views.FilaView.as_view(), name="fila"),
    path(
        "administracao/denuncias/<int:pk>/tratar/",
        views.TratarDenunciaView.as_view(),
        name="tratar",
    ),
    path(
        "administracao/denuncias/<int:pk>/abuso/",
        views.AbrirCasoView.as_view(),
        name="caso_abrir",
    ),
    path("administracao/abuso/", views.CasosView.as_view(), name="casos"),
    path("administracao/abuso/<int:pk>/", views.CasoView.as_view(), name="caso"),
    path("administracao/dados/", atendimento.BuscaDeContaView.as_view(), name="dados_busca"),
    path(
        "administracao/dados/<int:pk>/",
        atendimento.ContaAtendidaView.as_view(),
        name="dados_conta",
    ),
    path(
        "administracao/dados/<int:pk>/corrigir/",
        atendimento.CorrigirDadosView.as_view(),
        name="dados_corrigir",
    ),
    path(
        "administracao/dados/<int:pk>/baixar/",
        atendimento.ExportarDadosView.as_view(),
        name="dados_baixar",
    ),
]
