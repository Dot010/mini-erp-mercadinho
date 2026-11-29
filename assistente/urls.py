from django.urls import path

from .views import AcharView, PerguntarView, StatusView

urlpatterns = [
    path("assistente/", StatusView.as_view(), name="assistente"),
    path("assistente/perguntar/", PerguntarView.as_view(), name="assistente-perguntar"),
    path("assistente/achar/", AcharView.as_view(), name="assistente-achar"),
]
