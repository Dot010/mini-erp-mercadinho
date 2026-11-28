from django.urls import path

from .views import EuView, LoginView, SairView

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("eu/", EuView.as_view(), name="eu"),
    path("sair/", SairView.as_view(), name="sair"),
]