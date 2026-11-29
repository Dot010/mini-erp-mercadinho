from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import FornecedorViewSet, ImportarNfeView, NotaFiscalViewSet, PreviaNfeView

router = SimpleRouter()
router.register("fornecedores", FornecedorViewSet, basename="fornecedor")
router.register("notas", NotaFiscalViewSet, basename="nota")

urlpatterns = [
    path("notas/previa/", PreviaNfeView.as_view(), name="nota-previa"),
    path("notas/importar/", ImportarNfeView.as_view(), name="nota-importar"),
    *router.urls,
]
