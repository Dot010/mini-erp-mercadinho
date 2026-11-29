from rest_framework import serializers

from .models import Fornecedor, NotaFiscal


class FornecedorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fornecedor
        fields = ["id", "nome", "cnpj", "telefone", "email"]


class NotaFiscalSerializer(serializers.ModelSerializer):
    fornecedor = serializers.CharField(source="fornecedor.nome")
    importada_por = serializers.CharField(source="importada_por.first_name")

    class Meta:
        model = NotaFiscal
        fields = ["id", "chave", "numero", "fornecedor", "total", "importada_por", "importada_em"]


class ArquivoNfeSerializer(serializers.Serializer):
    arquivo = serializers.FileField()
