from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import PagamentoViewSet, WebhookMercadoPagoView

router = SimpleRouter()
router.register("pagamentos", PagamentoViewSet, basename="pagamento")

urlpatterns = [
    path(
        "pagamentos/webhook/mercadopago/",
        WebhookMercadoPagoView.as_view(),
        name="webhook-mercadopago",
    ),
    *router.urls,
]
