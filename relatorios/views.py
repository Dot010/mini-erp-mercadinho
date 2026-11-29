import csv
from datetime import timedelta

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from contas.permissoes import SoDono
from fiado.services import a_receber
from vendas.models import Venda

from .calculos import resumo, situacao_estoque, total_do_dia
from .models import Relatorio
from .serializers import RelatorioSerializer
from .tasks import gerar_relatorio

PERIGOSOS = ("=", "+", "-", "@", "\t", "\r")


def virgula(valor):
    """O Excel brasileiro lê 278,96, e não 278.96."""
    return valor.replace(".", ",")


def celula(texto):
    """Texto que começa com = + - @ vira fórmula no Excel. O ' na frente impede."""
    if texto.startswith(PERIGOSOS):
        return "'" + texto
    return texto


class PainelView(APIView):
    permission_classes = [SoDono]

    @extend_schema(responses=OpenApiTypes.OBJECT, description="O resumo de hoje e o estoque.")
    def get(self, request):
        hoje = timezone.localdate()
        return Response(
            {
                **resumo(hoje, hoje),
                "ontem": total_do_dia(hoje - timedelta(days=1)),
                **situacao_estoque(),
                "fiado_a_receber": str(a_receber()),
            }
        )


class RelatorioViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = RelatorioSerializer
    permission_classes = [SoDono]
    queryset = Relatorio.objects.all()

    def perform_create(self, serializer):
        relatorio = serializer.save(pedido_por=self.request.user)
        transaction.on_commit(lambda: gerar_relatorio.delay(relatorio.id))

    @action(detail=True, url_path="csv", url_name="csv")
    def baixar_csv(self, request, pk=None):
        relatorio = self.get_object()
        if relatorio.status != Relatorio.Status.PRONTO:
            return Response(
                {"detail": "O relatório ainda não está pronto."},
                status=status.HTTP_409_CONFLICT,
            )

        dados = relatorio.dados
        nome = f"relatorio_{relatorio.inicio}_{relatorio.fim}.csv"
        resposta = HttpResponse(content_type="text/csv; charset=utf-8")
        resposta["Content-Disposition"] = f'attachment; filename="{nome}"'
        resposta.write("\ufeff")

        escritor = csv.writer(resposta, delimiter=";")
        escritor.writerow(["Período", f"{relatorio.inicio} a {relatorio.fim}"])
        escritor.writerow(["Total vendido", virgula(dados["total"])])
        escritor.writerow(["Vendas", dados["vendas"]])
        escritor.writerow(["Ticket médio", virgula(dados["ticket_medio"])])
        if "lucro" in dados:  # relatórios antigos não têm o lucro
            escritor.writerow(["Lucro bruto", virgula(dados["lucro"])])
        escritor.writerow([])
        escritor.writerow(["Produto", "Quantidade", "Unidade"])
        for item in dados["mais_vendidos"]:
            qtd = str(item["quantidade"]).replace(".", ",")  # 3,75 para o Excel brasileiro
            escritor.writerow([celula(item["nome"]), qtd, item.get("unidade", "un")])
        escritor.writerow([])
        escritor.writerow(["Pagamento", "Vendas", "Total"])
        for linha in dados["por_pagamento"]:
            forma = Venda.Pagamento(linha["pagamento"]).label
            escritor.writerow([forma, linha["vendas"], virgula(linha["total"])])
        return resposta