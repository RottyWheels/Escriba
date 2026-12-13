from django.urls import path

from . import views

app_name = "atividades"

urlpatterns = [
    # professor: banco de textos motivadores (RF08 e RF34)
    path("textos/", views.TextoListaView.as_view(), name="texto_lista"),
    path("textos/novo/", views.TextoCriarView.as_view(), name="texto_criar"),
    path("textos/<int:pk>/", views.TextoDetalheView.as_view(), name="texto_detalhe"),
    path("textos/<int:pk>/editar/", views.TextoEditarView.as_view(), name="texto_editar"),
    path("textos/<int:pk>/duplicar/", views.TextoDuplicarView.as_view(), name="texto_duplicar"),
    path("textos/<int:pk>/excluir/", views.TextoExcluirView.as_view(), name="texto_excluir"),
    # professor e aluno, pelo escopo visiveis_para
    path("textos/<int:pk>/imagem/", views.TextoImagemView.as_view(), name="texto_imagem"),
    # professor: atividades (RF07, RF09 a RF11)
    path("atividades/", views.AtividadeListaView.as_view(), name="atividade_lista"),
    path("atividades/nova/", views.AtividadeCriarView.as_view(), name="atividade_criar"),
    path("atividades/<int:pk>/", views.AtividadeDetalheView.as_view(), name="atividade_detalhe"),
    path(
        "atividades/<int:pk>/editar/",
        views.AtividadeEditarView.as_view(),
        name="atividade_editar",
    ),
    # aluno (RF12 a RF14)
    path("minhas-atividades/", views.MinhasAtividadesView.as_view(), name="minhas_atividades"),
]
