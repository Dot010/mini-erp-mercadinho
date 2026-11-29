from decimal import Decimal

from rest_framework import serializers

from .models import Cliente, Recebimento
from .services import saldo

ZERO = Decimal("0.00")


class ClienteSerializer(serializers.ModelSerializer):
    deve = serializers.SerializerMethodField()
    disponivel = serializers.SerializerMethodField()

    class Meta:
        model = Cliente
        fields = ["id", "nome", "telefone", "limite", "ativo", "deve", "disponivel", "criado_em"]
        read_only_fields = ["criado_em"]

    def _deve(self, cliente):
        # Na lista, o "deve" já vem calculado pelo banco (com_saldo). Num cliente novo, não.
        deve = getattr(cliente, "deve", None)
        return saldo(cliente) if deve is None else Decimal(deve).quantize(Decimal("0.01"))

    def get_deve(self, cliente) -> str:
        return str(self._deve(cliente))

    def get_disponivel(self, cliente) -> str:
        return str(max(cliente.limite - self._deve(cliente), ZERO))


class RecebimentoSerializer(serializers.Serializer):
    valor = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    forma = serializers.ChoiceField(choices=Recebimento.Forma.choices)


class LinhaExtratoSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=["compra", "pagamento"])
    id = serializers.IntegerField()
    valor = serializers.DecimalField(max_digits=10, decimal_places=2)
    quando = serializers.DateTimeField()
    descricao = serializers.CharField()
