from django.conf import settings
from django.core.cache import cache
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from contas.models import Usuario
from contas.permissoes import PodeVender
from vendas.services import turno_aberto

from .models import Pagamento
from .provedores import ProvedorMercadoPago, assinatura_valida
from .serializers import NovoPagamentoSerializer, PagamentoSerializer, SimulacaoSerializer
from .services import aprovar, atualizar, cancelar, iniciar_pagamento, recusar, sincronizar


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
        pagamento = atualizar(self.get_object())
        # Com um banco de verdade, o aviso principal é o webhook. Se ele atrasar,
        # perguntamos ao banco, mas no máximo uma vez a cada 5 s por pagamento.
        if pagamento.provedor != "simulado" and cache.add(f"sinc:{pagamento.pk}", 1, 5):
            pagamento = sincronizar(pagamento)
        return Response(PagamentoSerializer(pagamento).data)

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


class WebhookMercadoPagoView(APIView):
    """O Mercado Pago avisa aqui quando um Pix muda de situação.

    Rota pública (o banco não tem login), por isso:
    1. confere a assinatura (HMAC) com o segredo: sem ela, 401;
    2. não acredita no corpo do aviso: pergunta o status para a API do Mercado Pago;
    3. é idempotente: o mesmo aviso duas vezes não vende duas vezes.
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    @extend_schema(exclude=True)
    def post(self, request):
        if settings.PAGAMENTO_PROVEDOR != ProvedorMercadoPago.nome:
            raise NotFound()
        corpo = request.data if isinstance(request.data, dict) else {}
        data_id = str(
            request.query_params.get("data.id") or (corpo.get("data") or {}).get("id") or ""
        )
        if not assinatura_valida(
            request.headers.get("x-signature", ""),
            request.headers.get("x-request-id", ""),
            data_id,
            settings.MERCADOPAGO_WEBHOOK_SECRET,
        ):
            return Response(status=status.HTTP_401_UNAUTHORIZED)

        pagamento = Pagamento.objects.filter(
            provedor=ProvedorMercadoPago.nome, id_externo=data_id
        ).first()
        if pagamento:
            sincronizar(atualizar(pagamento))
        # 200 mesmo quando não conhecemos o id: senão o banco fica reenviando.
        return Response(status=status.HTTP_200_OK)
