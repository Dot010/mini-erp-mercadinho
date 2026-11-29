from django.contrib import admin

from .models import Pagamento


@admin.register(Pagamento)
class PagamentoAdmin(admin.ModelAdmin):
    list_display = ["id", "forma", "status", "valor", "operador", "venda", "criado_em"]
    list_filter = ["forma", "status", "provedor"]
    readonly_fields = [f.name for f in Pagamento._meta.fields]

    def has_add_permission(self, request):
        return False
