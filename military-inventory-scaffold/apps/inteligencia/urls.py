from django.urls import path

from . import views

app_name = "inteligencia"

urlpatterns = [
    path("", views.paso_list, name="paso_list"),
    path("registrar/", views.paso_registrar, name="paso_registrar"),
    path("personas/<int:pk>/", views.persona_detalle, name="persona_detalle"),
    path("personas/<int:pk>/editar/", views.persona_editar, name="persona_editar"),
    path("personas/<int:pk>/foto/", views.persona_foto, name="persona_foto"),
]
