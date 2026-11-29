from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError

from .models import Chamado, ItemVenda, Turno, Venda
from .services import cancelar_venda


class ItemVendaInline(admin.TabularInline):
    model = ItemVenda
    fields = ["produto", "quantidade", "preco_unitario", "subtotal"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Venda)
class VendaAdmin(admin.ModelAdmin):
    list_display = ["__str__", "criada_em", "operador", "pagamento", "total", "status"]
    list_filter = ["status", "pagamento", "criada_em"]
    readonly_fields = ["operador", "pagamento", "status", "total", "criada_em"]
    inlines = [ItemVendaInline]
    actions = ["cancelar"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Cancelar as vendas selecionadas")
    def cancelar(self, request, queryset):
        for venda in queryset:
            try:
                cancelar_venda(venda, request.user)
                self.message_user(request, f"{venda} cancelada.")
            except (PermissionDenied, ValidationError) as erro:
                self.message_user(request, f"{venda}: {erro.args[0]}", messages.ERROR)


@admin.register(Chamado)
class ChamadoAdmin(admin.ModelAdmin):
    list_display = ["__str__", "totem", "motivo", "status", "liberado_por", "criado_em"]
    list_filter = ["status"]
    readonly_fields = ["totem", "motivo", "status", "liberado_por", "liberado_em"]

@admin.register(Turno)
class TurnoAdmin(admin.ModelAdmin):
    list_display = ["id", "caixa", "aberto_em", "fechado_em", "fundo", "esperado", "contado"]
    list_filter = ["caixa"]
    readonly_fields = ["caixa", "fundo", "aberto_em", "fechado_em", "esperado", "contado"]

    def has_add_permission(self, request):
        return False  # o turno abre pela tela do caixa
