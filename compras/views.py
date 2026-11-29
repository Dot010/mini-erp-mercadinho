from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from contas.permissoes import DonoOuEstoquista

from .models import Fornecedor, NotaFiscal
from .nfe import TAMANHO_MAXIMO, ler_nfe
from .serializers import ArquivoNfeSerializer, FornecedorSerializer, NotaFiscalSerializer
from .services import importar, previa


class FornecedorViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = FornecedorSerializer
    permission_classes = [DonoOuEstoquista]
    queryset = Fornecedor.objects.all()
    http_method_names = ["get", "post", "patch"]


class NotaFiscalViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = NotaFiscalSerializer
    permission_classes = [DonoOuEstoquista]
    queryset = NotaFiscal.objects.select_related("fornecedor", "importada_por")


def _ler_arquivo(request):
    entrada = ArquivoNfeSerializer(data=request.data)
    entrada.is_valid(raise_exception=True)
    arquivo = entrada.validated_data["arquivo"]
    # Lê no máximo 1 byte a mais que o limite: o ler_nfe recusa se passar.
    return ler_nfe(arquivo.read(TAMANHO_MAXIMO + 1))


class PreviaNfeView(APIView):
    """Sobe o XML e vê o que vai acontecer, sem gravar nada."""

    permission_classes = [DonoOuEstoquista]
    parser_classes = [MultiPartParser]

    @extend_schema(request=ArquivoNfeSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        return Response(previa(_ler_arquivo(request)))


class ImportarNfeView(APIView):
    """Importa de verdade: entrada no estoque, custo atualizado, fornecedor cadastrado."""

    permission_classes = [DonoOuEstoquista]
    parser_classes = [MultiPartParser]

    @extend_schema(request=ArquivoNfeSerializer, responses=NotaFiscalSerializer)
    def post(self, request):
        nota, novos = importar(_ler_arquivo(request), request.user)
        dados = NotaFiscalSerializer(nota).data
        return Response({**dados, "produtos_novos": novos}, status=status.HTTP_201_CREATED)
