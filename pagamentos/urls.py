from rest_framework.routers import SimpleRouter

from .views import PagamentoViewSet

router = SimpleRouter()
router.register("pagamentos", PagamentoViewSet, basename="pagamento")

urlpatterns = router.urls
