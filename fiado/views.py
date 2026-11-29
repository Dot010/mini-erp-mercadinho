from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from contas.permissoes import DonoOuCaixa, SoDono

from .models import Cliente
from .serializers import ClienteSerializer, LinhaExtratoSerializer, RecebimentoSerializer
from .services import com_saldo, extrato, receber


class ClienteViewSet(viewsets.ModelViewSet):
    """A caderneta: o caixa consulta e recebe; só o dono cadastra e muda o limite."""

    serializer_class = ClienteSerializer
    http_method_names = ["get", "post", "patch"]

    def get_permissions(self):
        if self.action in ("create", "partial_update"):
            return [SoDono()]
        return [DonoOuCaixa()]

    def get_queryset(self):
        clientes = com_saldo(Cliente.objects.all())
        busca = self.request.query_params.get("busca")
        if busca:
            clientes = clientes.filter(nome__icontains=busca)
        return clientes

    @extend_schema(responses=LinhaExtratoSerializer(many=True))
    @action(detail=True)
    def extrato(self, request, pk=None):
        return Response(LinhaExtratoSerializer(extrato(self.get_object()), many=True).data)

    @extend_schema(request=RecebimentoSerializer, responses=ClienteSerializer)
    @action(detail=True, methods=["post"])
    def receber(self, request, pk=None):
        cliente = self.get_object()
        entrada = RecebimentoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        receber(cliente, dados["valor"], dados["forma"], request.user)
        cliente = self.get_queryset().get(pk=cliente.pk)  # com o saldo novo
        return Response(ClienteSerializer(cliente).data, status=status.HTTP_201_CREATED)
