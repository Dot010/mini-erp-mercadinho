from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from contas.models import Usuario
from contas.permissoes import DonoOuCaixa, PodeVender, SoTotem

from .models import Chamado, Venda
from .serializers import (
    ChamadoSerializer,
    ContagemSerializer,
    NovaVendaSerializer,
    SangriaSerializer,
    TurnoSerializer,
    VendaSerializer,
)
from .services import (
    abrir_chamado,
    abrir_turno,
    cancelar_chamado,
    cancelar_venda,
    fechar_turno,
    liberar_chamado,
    registrar_sangria,
    registrar_venda,
    turno_aberto,
)


class VendaViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = VendaSerializer
    permission_classes = [PodeVender]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # só o gerador da documentação
            return Venda.objects.none()
        vendas = Venda.objects.select_related("operador", "cliente").prefetch_related(
            "itens__produto"
        )
        if self.request.user.papel == Usuario.Papel.DONO:
            return vendas
        return vendas.filter(operador=self.request.user)

    def create(self, request):
        entrada = NovaVendaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)

        itens = [
            (item["produto"], item["quantidade"])
            for item in entrada.validated_data["itens"]
        ]
        dados = entrada.validated_data

        # O caixa só vende com o turno aberto (o dono pode vender sem).
        turno = turno_aberto(request.user)
        if turno is None and request.user.papel == Usuario.Papel.CAIXA:
            raise ValidationError({"detail": "Abra o caixa antes de vender."})

        venda = registrar_venda(
            request.user,
            itens,
            dados["pagamento"],
            chamado=dados.get("chamado"),
            desconto=dados["desconto"],
            pin_dono=dados.get("pin_dono", ""),
            recebido=dados.get("recebido"),
            turno=turno,
            cpf=dados["cpf"],
            cliente=dados.get("cliente"),
        )
        return Response(VendaSerializer(venda).data, status=status.HTTP_201_CREATED)

    def get_throttles(self):
        # Venda com desconto confere um PIN: entra no limite de tentativas de PIN.
        if self.action == "create" and self.request.data.get("desconto"):
            self.throttle_scope = "pin"
        return super().get_throttles()

    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        venda = cancelar_venda(self.get_object(), request.user)
        return Response(VendaSerializer(venda).data)

class ChamadoViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = ChamadoSerializer


    def get_permissions(self):
        if self.action in ("create", "cancelar"):
            return [SoTotem()]
        if self.action == "liberar":
            return[DonoOuCaixa()]
        return[PodeVender()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # só o gerador da documentação
            return Chamado.objects.none()
        chamados = Chamado.objects.select_related("totem", "liberado_por")
        if self.request.user.papel == Usuario.Papel.TOTEM:
            return chamados.filter(totem=self.request.user)
        if self.action == "list":
            return chamados.filter(status=Chamado.Status.ABERTO)
        return chamados

    def create(self, request):
        entrada = self.get_serializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        chamado = abrir_chamado(request.user, entrada.validated_data["motivo"])
        return Response(
            self.get_serializer(chamado).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"])
    def liberar(self, request, pk=None):
        chamado = liberar_chamado(self.get_object(), request.user)
        return Response(self.get_serializer(chamado).data)

    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        chamado = cancelar_chamado(self.get_object(), request.user)
        return Response(self.get_serializer(chamado).data)


class TurnoView(APIView):
    """GET: o turno aberto (ou null). POST: abre o caixa com o fundo de troco."""

    permission_classes = [DonoOuCaixa]

    @extend_schema(responses=TurnoSerializer)
    def get(self, request):
        turno = turno_aberto(request.user)
        return Response(TurnoSerializer(turno).data if turno else None)

    @extend_schema(request=TurnoSerializer, responses=TurnoSerializer)
    def post(self, request):
        entrada = TurnoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        turno = abrir_turno(request.user, entrada.validated_data["fundo"])
        return Response(TurnoSerializer(turno).data, status=status.HTTP_201_CREATED)


def _turno_ou_erro(usuario):
    turno = turno_aberto(usuario)
    if turno is None:
        raise ValidationError({"detail": "Seu caixa não está aberto."})
    return turno


class SangriaView(APIView):
    permission_classes = [DonoOuCaixa]

    @extend_schema(request=SangriaSerializer, responses=TurnoSerializer)
    def post(self, request):
        turno = _turno_ou_erro(request.user)
        entrada = SangriaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        registrar_sangria(turno, dados["valor"], dados.get("motivo", ""))
        return Response(TurnoSerializer(turno).data, status=status.HTTP_201_CREATED)


class FecharTurnoView(APIView):
    permission_classes = [DonoOuCaixa]

    @extend_schema(request=ContagemSerializer, responses=TurnoSerializer)
    def post(self, request):
        turno = _turno_ou_erro(request.user)
        entrada = ContagemSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        turno = fechar_turno(turno, entrada.validated_data["contado"])
        return Response(TurnoSerializer(turno).data)
