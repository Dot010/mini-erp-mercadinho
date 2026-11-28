from rest_framework import serializers

from .models import Movimentacao, Produto

QUEM_VE_O_CUSTO = ("dono", "estoquista")


class ProdutoSerializer(serializers.ModelSerializer):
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
        ]
        read_only_fields = ["estoque"]

    def to_representation(self, produto):
        dados = super().to_representation(produto)
        # O caixa e o totem não precisam saber quanto o mercado paga: menor privilégio.
        pedido = self.context.get("request")
        papel = getattr(getattr(pedido, "user", None), "papel", None)
        if papel not in QUEM_VE_O_CUSTO:
            dados.pop("custo")
        return dados


class MovimentacaoSerializer(serializers.ModelSerializer):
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