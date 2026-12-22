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
    # reescrita da redação corrigida (ADR 0051)
    path("redacoes/<int:pk>/reescrever/", views.ReescreverView.as_view(), name="reescrever"),
    path(
        "redacoes/<int:pk>/reescrever/rascunho/",
        views.RascunhoDaReescritaView.as_view(),
        name="rascunho_reescrita",
    ),
    path(
        "redacoes/<int:pk>/reescrever/rascunho/descartar/",
        views.DescartarRascunhoDaReescritaView.as_view(),
        name="descartar_rascunho_reescrita",
    ),
    path("minhas-redacoes/", views.MinhasRedacoesView.as_view(), name="minhas_redacoes"),
    # professor (RF19)
    path("redacoes/", views.RedacaoListaView.as_view(), name="lista"),
    # professor: prazo por aluno (ADR 0058)
    path("atividades/<int:pk>/prazos/", views.PrazosView.as_view(), name="prazos"),
    path(
        "atividades/<int:pk>/prazos/<int:aluno_id>/remover/",
        views.RemoverPrazoView.as_view(),
        name="remover_prazo",
    ),
    # aluno autor e professor da turma, pelo escopo visiveis_para
    path("redacoes/<int:pk>/", views.RedacaoDetalheView.as_view(), name="detalhe"),
    path("redacoes/<int:pk>/pdf/", views.RedacaoPdfView.as_view(), name="pdf"),
]
