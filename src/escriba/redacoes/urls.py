from django.urls import path

from . import views

app_name = "redacoes"

urlpatterns = [
    # aluno (RF12, RF15 a RF18 e RF31)
    path("minhas-atividades/", views.MinhasAtividadesView.as_view(), name="minhas_atividades"),
    path("atividades/<int:pk>/redacao/", views.EnviarView.as_view(), name="enviar"),
    path("atividades/<int:pk>/rascunho/", views.RascunhoView.as_view(), name="rascunho"),
    path(
        "atividades/<int:pk>/rascunho/descartar/",
        views.DescartarRascunhoView.as_view(),
        name="descartar_rascunho",
    ),
    path("minhas-redacoes/", views.MinhasRedacoesView.as_view(), name="minhas_redacoes"),
    # professor (RF19)
    path("redacoes/", views.RedacaoListaView.as_view(), name="lista"),
    # aluno autor e professor da turma, pelo escopo visiveis_para
    path("redacoes/<int:pk>/", views.RedacaoDetalheView.as_view(), name="detalhe"),
    path("redacoes/<int:pk>/pdf/", views.RedacaoPdfView.as_view(), name="pdf"),
]
