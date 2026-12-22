from django.urls import path

from . import views

app_name = "correcao"

urlpatterns = [
    path("painel/notas/", views.NotasGeralView.as_view(), name="notas_geral"),
    path("minha-evolucao/", views.MinhaEvolucaoView.as_view(), name="minha_evolucao"),
    path("turmas/<int:pk>/notas/", views.NotasDaTurmaView.as_view(), name="notas_turma"),
    path("redacoes/<int:pk>/correcao/", views.CorrigirView.as_view(), name="corrigir"),
    path("redacoes/<int:pk>/correcao/marcadores/", views.MarcarView.as_view(), name="marcar"),
    path(
        "redacoes/<int:pk>/correcao/marcadores/<int:marcador>/excluir/",
        views.ExcluirMarcadorView.as_view(),
        name="excluir_marcador",
    ),
    path("redacoes/<int:pk>/correcao/notas/", views.NotasView.as_view(), name="notas"),
    path("redacoes/<int:pk>/correcao/reabrir/", views.ReabrirView.as_view(), name="reabrir"),
    path("redacoes/<int:pk>/resultado/", views.ResultadoView.as_view(), name="resultado"),
    path("redacoes/<int:pk>/comparar/", views.CompararView.as_view(), name="comparar"),
    path(
        "redacoes/<int:pk>/resultado/pdf/",
        views.ResultadoPdfView.as_view(),
        name="resultado_pdf",
    ),
]
