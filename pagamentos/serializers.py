from rest_framework import serializers

from vendas.serializers import NovaVendaSerializer, VendaSerializer

from .models import Pagamento


class NovoPagamentoSerializer(NovaVendaSerializer):
    """Igual a uma venda nova, mas só Pix ou cartão (dinheiro vai direto em /vendas/)."""

    pagamento = serializers.ChoiceField(choices=Pagamento.Forma.choices)


class PagamentoSerializer(serializers.ModelSerializer):
    venda = VendaSerializer(read_only=True)
    simulado = serializers.SerializerMethodField()

    class Meta:
        model = Pagamento
        fields = [
            "id", "forma", "status", "valor", "qr_code", "expira_em", "motivo", "venda",
            "simulado",
        ]

    def get_simulado(self, pagamento) -> bool:
        return pagamento.provedor == "simulado"


class SimulacaoSerializer(serializers.Serializer):
    resultado = serializers.ChoiceField(choices=["aprovado", "recusado"])
