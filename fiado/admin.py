from django.contrib import admin

from .models import Cliente, Recebimento


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ["nome", "telefone", "limite", "ativo"]
    search_fields = ["nome", "telefone"]


@admin.register(Recebimento)
class RecebimentoAdmin(admin.ModelAdmin):
    list_display = ["criado_em", "cliente", "valor", "forma", "recebido_por"]
    readonly_fields = [f.name for f in Recebimento._meta.fields]

    def has_add_permission(self, request):
        return False
