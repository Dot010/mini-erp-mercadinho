from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from estoque.models import Movimentacao, Produto
from vendas.models import ItemVenda, Venda

ZERO = Decimal("0.00")


def dinheiro(valor):
    """Decimal vira texto com 2 casas: o JSON não tem Decimal."""
    return str((valor or ZERO).quantize(Decimal("0.01")))


def quantidade(valor):
    """Quantidade vira número: 12 (unidades) ou 3.75 (kg). Também cabe no JSON."""
    valor = Decimal(valor or 0).quantize(Decimal("0.001"))
    return int(valor) if valor == valor.to_integral_value() else float(valor)


def resumo(inicio, fim):
    """Os números das vendas do dia `inicio` ao dia `fim` (os dois entram)."""
    finalizadas = Venda.objects.filter(
        criada_em__date__range=(inicio, fim),
        status=Venda.Status.FINALIZADA,
    )

    totais = finalizadas.aggregate(total=Sum("total"), vendas=Count("id"))
    total = totais["total"] or ZERO
    vendas = totais["vendas"]

    por_pagamento = finalizadas.values("pagamento").annotate(
        vendas=Count("id"), total=Sum("total")
    )


    itens = ItemVenda.objects.filter(venda__in=finalizadas)
    # Lucro bruto = (preço - custo) x quantidade, somado no banco.
    margem_do_item = ExpressionWrapper(
        (F("preco_unitario") - F("custo_unitario")) * F("quantidade"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )
    lucro = itens.aggregate(lucro=Sum(margem_do_item))["lucro"] or ZERO
    # O desconto sai do lucro: o mercado recebeu menos pelo mesmo custo.
    lucro -= finalizadas.aggregate(descontos=Sum("desconto"))["descontos"] or ZERO

    por_dia = (
        finalizadas.annotate(dia=TruncDate("criada_em"))
        .values("dia")
        .annotate(vendas=Count("id"), total=Sum("total"))
        .order_by("dia")
    )

    movimento = Movimentacao.objects.filter(criado_em__date__range=(inicio, fim)).aggregate(
        entradas=Sum("quantidade", filter=Q(tipo=Movimentacao.Tipo.ENTRADA)),
        saidas=Sum("quantidade", filter=Q(tipo=Movimentacao.Tipo.SAIDA)),
    )

    mais_vendidos = (
        itens
        .values(nome=F("produto__nome"), unidade=F("produto__unidade"))
        .annotate(vendido=Sum("quantidade"))
        .order_by("-vendido")[:5]
    )
    return {
        "inicio": inicio.isoformat(),
        "fim": fim.isoformat(),
        "total": dinheiro(total),
        "vendas": vendas,
        "ticket_medio": dinheiro(total / vendas if vendas else ZERO),
        "lucro": dinheiro(lucro),
        "margem": round(float(lucro / total * 100), 1) if total else 0.0,
        "por_pagamento": [
            {
                "pagamento": linha["pagamento"],
                "vendas": linha["vendas"],
                "total": dinheiro(linha["total"]),
            }
            for linha in por_pagamento
        ],
        "mais_vendidos": [
            {
                "nome": linha["nome"],
                "unidade": linha["unidade"],
                "quantidade": quantidade(linha["vendido"]),
            }
            for linha in mais_vendidos
        ],
        "por_dia": [
            {
                "dia": linha["dia"].isoformat(),
                "vendas": linha["vendas"],
                "total": dinheiro(linha["total"]),
            }
            for linha in por_dia
        ],
        "movimento": {
            "entradas": quantidade(movimento["entradas"]),
            "saidas": quantidade(movimento["saidas"]),
        },
    }


def situacao_estoque():
    """Para o painel: o que precisa repor, o que vence logo e a rosca do estoque."""
    hoje = timezone.localdate()
    ativos = Produto.objects.filter(ativo=True)

    repor = ativos.filter(estoque__lte=F("estoque_minimo")).order_by("estoque", "nome")
    vencendo = ativos.filter(
        validade__isnull=False, validade__lte=hoje + timedelta(days=7)
    ).order_by("validade")

    return {
        "situacao": ativos.aggregate(
            ok=Count("id", filter=Q(estoque__gt=F("estoque_minimo"))),
            acabando=Count("id", filter=Q(estoque__gt=0, estoque__lte=F("estoque_minimo"))),
            sem=Count("id", filter=Q(estoque=0)),
        ),
        "repor": [
            {
                "nome": p.nome,
                "unidade": p.unidade,
                "estoque": quantidade(p.estoque),
                "estoque_minimo": quantidade(p.estoque_minimo),
            }
            for p in repor
        ],
        "vencendo": [
            {"nome": p.nome, "validade": p.validade.isoformat(), "vencido": p.validade < hoje}
            for p in vencendo
        ],
    }


def total_do_dia(dia):
    return dinheiro(
        Venda.objects.filter(criada_em__date=dia, status=Venda.Status.FINALIZADA).aggregate(
            total=Sum("total")
        )["total"]
    )