from django.urls import path

from redawrite.nucleo import views as nucleo_views

urlpatterns = [
    path("", nucleo_views.inicio, name="inicio"),
    path("healthz", nucleo_views.healthz, name="healthz"),
]
