from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from contas.models import Usuario
from contas.permissoes import PodeVender
from vendas.services import turno_aberto

from .models import Pagamento
from .serializers import NovoPagamentoSerializer, PagamentoSerializer, SimulacaoSerializer
from .services import aprovar, atualizar, cancelar, iniciar_pagamento, recusar


class PagamentoViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Pix e cartão: cria a cobrança, a tela pergunta o status e a venda nasce na aprovação."""

    serializer_class = PagamentoSerializer
    permission_classes = [PodeVender]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Pagamento.objects.none()
        pagamentos = Pagamento.objects.select_related("venda")
        if self.request.user.papel == Usuario.Papel.DONO:
            return pagamentos
        return pagamentos.filter(operador=self.request.user)  # cada um vê só os seus

    @extend_schema(request=NovoPagamentoSerializer, responses=PagamentoSerializer)
    def create(self, request):
        entrada = NovoPagamentoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        if request.user.papel == Usuario.Papel.CAIXA and turno_aberto(request.user) is None:
            raise ValidationError({"detail": "Abra o caixa antes de vender."})

        pagamento = iniciar_pagamento(
            request.user,
            dados["pagamento"],
            [(item["produto"], item["quantidade"]) for item in dados["itens"]],
            chamado=dados.get("chamado"),
            desconto=dados["desconto"],
            pin_dono=dados.get("pin_dono", ""),
            cpf=dados["cpf"],
        )
        return Response(PagamentoSerializer(pagamento).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        # A tela pergunta a cada 2 segundos: "já pagou?". É aqui que o QR vence.
        return Response(PagamentoSerializer(atualizar(self.get_object())).data)

    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        return Response(PagamentoSerializer(cancelar(self.get_object())).data)

    @extend_schema(request=SimulacaoSerializer, responses=PagamentoSerializer)
    @action(detail=True, methods=["post"])
    def simular(self, request, pk=None):
        """Faz o papel do banco na demo. Com um provedor de verdade, esta rota não existe."""
        pagamento = self.get_object()
        if pagamento.provedor != "simulado":
            raise NotFound()
        entrada = SimulacaoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        if entrada.validated_data["resultado"] == "aprovado":
            pagamento = aprovar(pagamento)
        else:
            cartao = pagamento.forma == Pagamento.Forma.CARTAO
            motivo = "Cartão recusado pelo banco." if cartao else "Pix recusado."
            pagamento = recusar(pagamento, motivo)
        return Response(PagamentoSerializer(pagamento).data)
