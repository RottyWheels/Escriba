from django.contrib.auth.decorators import login_not_required
from django.urls import path

from . import views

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
]
