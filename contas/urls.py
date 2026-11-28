from django.urls import path

from .views import (
    ConferirPinView,
    EuView,
    LoginView,
    MeuPinView,
    SairView,
    resetar_demo,
)

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("eu/", EuView.as_view(), name="eu"),
    path("sair/", SairView.as_view(), name="sair"),
    path("eu/pin/", MeuPinView.as_view(), name="meu-pin"),
    path("pin/conferir/", ConferirPinView.as_view(), name="conferir-pin"),
    path("demo/resetar/", resetar_demo, name="resetar-demo"),
]