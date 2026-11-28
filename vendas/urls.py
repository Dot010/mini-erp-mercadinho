from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import ChamadoViewSet, FecharTurnoView, SangriaView, TurnoView, VendaViewSet

router = SimpleRouter()
router.register("vendas", VendaViewSet, basename="venda")
router.register("chamados", ChamadoViewSet, basename="chamado")

urlpatterns = [
    path("turno/", TurnoView.as_view(), name="turno"),
    path("turno/sangria/", SangriaView.as_view(), name="sangria"),
    path("turno/fechar/", FecharTurnoView.as_view(), name="fechar-turno"),
    *router.urls,
]
