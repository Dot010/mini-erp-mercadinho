from decimal import Decimal

from rest_framework import serializers

from .models import QUANTIDADE, Movimentacao, Produto

QUEM_VE_O_CUSTO = ("dono", "estoquista")


class Quantidade(serializers.DecimalField):
    """Quantidade vai como número no JSON (0.35), não como texto ("0.350").

    O preço continua texto: dinheiro não pode virar float. Quantidade pode: o front só
    mostra e soma gramas, e quem confere de verdade é o servidor, com Decimal.
    """

    def __init__(self, **opcoes):
        super().__init__(**QUANTIDADE, coerce_to_string=False, **opcoes)


class ProdutoSerializer(serializers.ModelSerializer):
    estoque = Quantidade(read_only=True)
    estoque_minimo = Quantidade(min_value=Decimal("0"), required=False)

    class Meta:
        model = Produto
        fields = [
            "id",
            "nome",
            "codigo_barras",
            "preco",
            "custo",
            "estoque",
            "estoque_minimo",
            "ativo",
            "restrito",
            "categoria",
            "unidade",
            "descricao",
            "validade",
            "codigo_balanca",
        ]

    def validate(self, dados):
        unidade = dados.get("unidade", getattr(self.instance, "unidade", Produto.Unidade.UN))
        if dados.get("codigo_balanca") and unidade != Produto.Unidade.KG:
            raise serializers.ValidationError(
                {"codigo_balanca": "Só produto vendido por kg tem código na balança."}
            )
        return dados

    def to_representation(self, produto):
        dados = super().to_representation(produto)
        # O caixa e o totem não precisam saber quanto o mercado paga: menor privilégio.
        pedido = self.context.get("request")
        papel = getattr(getattr(pedido, "user", None), "papel", None)
        if papel not in QUEM_VE_O_CUSTO:
            dados.pop("custo")
        return dados


class MovimentacaoSerializer(serializers.ModelSerializer):
    quantidade = Quantidade(min_value=Decimal("0.001"))
    produto_nome = serializers.CharField(source="produto.nome", read_only=True)
    usuario_nome = serializers.CharField(source="usuario.first_name", read_only=True)

    class Meta:
        model = Movimentacao
        fields = [
            "id",
            "produto",
            "produto_nome",
            "tipo",
            "quantidade",
            "motivo",
            "usuario_nome",
            "criado_em",
        ]