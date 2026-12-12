from django.urls import path

from . import views

app_name = "contas"

urlpatterns = [
    path("termos/", views.termos, name="termos"),
    path("painel/", views.PainelView.as_view(), name="painel"),
]
