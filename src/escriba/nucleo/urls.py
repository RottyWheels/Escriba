from django.urls import path

from . import views

app_name = "nucleo"

urlpatterns = [
    path("avisos/", views.avisos, name="avisos"),
    path("tema/", views.trocar_tema, name="tema"),
    path("avisos/<int:pk>/lido/", views.marcar_aviso_lido, name="aviso_lido"),
    path("avisos/lidos/", views.marcar_avisos_lidos, name="avisos_lidos"),
]
