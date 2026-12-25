from django.urls import path

from . import views

app_name = "atividades"

urlpatterns = [
    # professor e aluno, pelo escopo visiveis_para
    path("textos/<int:pk>/imagem/", views.TextoImagemView.as_view(), name="texto_imagem"),
    # professor: atividades (RF07, RF09 a RF11)
    path("atividades/", views.AtividadeListaView.as_view(), name="atividade_lista"),
    path("atividades/nova/", views.AtividadeCriarView.as_view(), name="atividade_criar"),
    path(
        "atividades/nova/temas/<slug:categoria>/", views.TemaListaView.as_view(), name="tema_lista"
    ),
    path("atividades/nova/tema/", views.AtividadeEscreverView.as_view(), name="atividade_escrever"),
    path("atividades/<int:pk>/", views.AtividadeDetalheView.as_view(), name="atividade_detalhe"),
    path(
        "atividades/<int:pk>/editar/",
        views.AtividadeEditarView.as_view(),
        name="atividade_editar",
    ),
]
