from django.contrib import admin

from .models import Fornecedor, NotaFiscal


@admin.register(Fornecedor)
class FornecedorAdmin(admin.ModelAdmin):
    list_display = ["nome", "cnpj", "telefone", "email"]
    search_fields = ["nome", "cnpj"]


@admin.register(NotaFiscal)
class NotaFiscalAdmin(admin.ModelAdmin):
    list_display = ["numero", "fornecedor", "total", "importada_por", "importada_em"]
    readonly_fields = ["chave", "numero", "fornecedor", "total", "importada_por", "importada_em"]

    def has_add_permission(self, request):
        return False  # a nota entra pela tela de compras
