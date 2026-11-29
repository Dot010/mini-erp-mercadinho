from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    ConferirPinView,
    EquipeViewSet,
    EuView,
    LoginView,
    MeuPinView,
    SairView,
    TrocarSenhaView,
    resetar_demo,
)

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("eu/", EuView.as_view(), name="eu"),
    path("sair/", SairView.as_view(), name="sair"),
    path("eu/pin/", MeuPinView.as_view(), name="meu-pin"),
    path("eu/senha/", TrocarSenhaView.as_view(), name="trocar-senha"),
    path("pin/conferir/", ConferirPinView.as_view(), name="conferir-pin"),
    path("demo/resetar/", resetar_demo, name="resetar-demo"),
]

router = SimpleRouter()
router.register("equipe", EquipeViewSet, basename="equipe")
urlpatterns += router.urls
