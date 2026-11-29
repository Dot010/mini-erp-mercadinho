from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from .saude import saude

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("contas.urls")),
    path("api/", include("estoque.urls")),
    path("api/", include("vendas.urls")),
    path("api-auth/", include("rest_framework.urls")),
    path("api/", include("relatorios.urls")),
    path("api/compras/", include("compras.urls")),
    path("api/", include("pagamentos.urls")),
    path("api/", include("fiado.urls")),
    path("api/", include("assistente.urls")),
    path("api/health/", saude, name="saude"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]