from decimal import Decimal

from rest_framework import serializers

from estoque.models import Produto
from estoque.serializers import Quantidade
from fiado.models import Cliente

from .documentos import cpf_valido, mascarar_cpf, so_numeros
from .models import Chamado, ItemVenda, Sangria, Turno, Venda
from .services import dinheiro_na_gaveta


class ItemEntradaSerializer(serializers.Serializer):
    produto = serializers.SlugRelatedField(
        slug_field="codigo_barras", queryset=Produto.objects.all()
    )
    quantidade = Quantidade(min_value=Decimal("0.001"))


class NovaVendaSerializer(serializers.Serializer):
    pagamento = serializers.ChoiceField(choices=Venda.Pagamento.choices)
    itens = ItemEntradaSerializer(many=True, allow_empty=False)
    chamado = serializers.PrimaryKeyRelatedField(
        queryset=Chamado.objects.all(), required=False, allow_null=True
    )
    desconto = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.00"), required=False,
        default=Decimal("0.00"),
    )
    pin_dono = serializers.CharField(required=False, allow_blank=True, write_only=True)
    recebido = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.00"), required=False,
        allow_null=True,
    )
    cpf = serializers.CharField(required=False, allow_blank=True, default="")
    cliente = serializers.PrimaryKeyRelatedField(
        queryset=Cliente.objects.all(), required=False, allow_null=True
    )

    def validate_cpf(self, cpf):
        cpf = so_numeros(cpf)
        if cpf and not cpf_valido(cpf):
            raise serializers.ValidationError("CPF inválido.")
        return cpf


class ItemVendaSerializer(serializers.ModelSerializer):
    produto = serializers.CharField(source="produto.nome")
    unidade = serializers.CharField(source="produto.unidade")
    quantidade = Quantidade()
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        model = ItemVenda
        fields = ["produto", "unidade", "quantidade", "preco_unitario", "subtotal"]


class VendaSerializer(serializers.ModelSerializer):
    operador = serializers.CharField(source="operador.first_name")
    itens = ItemVendaSerializer(many=True)

    troco = serializers.SerializerMethodField()
    cpf = serializers.SerializerMethodField()
    cliente = serializers.SerializerMethodField()

    class Meta:
        model = Venda
        fields = [
            "id", "operador", "pagamento", "status", "total", "desconto", "recebido", "troco",
            "cpf", "cliente", "criada_em", "itens",
        ]

    def get_cliente(self, venda) -> str | None:
        return venda.cliente.nome if venda.cliente else None

    def get_cpf(self, venda) -> str:
        return mascarar_cpf(venda.cpf)

    def get_troco(self, venda) -> str | None:
        if venda.recebido is None:
            return None
        return str(venda.recebido - venda.total)


class SangriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sangria
        fields = ["id", "valor", "motivo", "criada_em"]
        read_only_fields = ["criada_em"]


class TurnoSerializer(serializers.ModelSerializer):
    sangrias = SangriaSerializer(many=True, read_only=True)
    na_gaveta = serializers.SerializerMethodField()
    vendas = serializers.IntegerField(source="vendas.count", read_only=True)
    diferenca = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Turno
        fields = [
            "id", "fundo", "aberto_em", "fechado_em", "vendas", "sangrias", "na_gaveta",
            "esperado", "contado", "diferenca",
        ]
        read_only_fields = ["aberto_em", "fechado_em", "esperado", "contado"]

    def get_na_gaveta(self, turno) -> str | None:
        return None if turno.fechado_em else str(dinheiro_na_gaveta(turno))


class ContagemSerializer(serializers.Serializer):
    contado = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0"))

class ChamadoSerializer(serializers.ModelSerializer):
    totem = serializers.CharField(source="totem.first_name", read_only=True)
    liberado_por = serializers.CharField(
        source="liberado_por.first_name", read_only=True, default=None
    )

    class Meta:
        model = Chamado
        fields = ["id", "totem", "motivo", "status", "liberado_por", "criado_em"]
        read_only_fields=["status"]