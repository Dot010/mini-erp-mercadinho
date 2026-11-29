from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import DecimalField, F, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from contas.models import Usuario
from vendas.models import Turno, Venda

from .models import Cliente, Recebimento

ZERO = Decimal("0.00")
DINHEIRO = DecimalField(max_digits=12, decimal_places=2)


def _soma(consulta, campo):
    """Uma subconsulta "some o campo deste cliente". Coalesce: sem nada, vale 0."""
    somado = consulta.filter(cliente=OuterRef("pk")).values("cliente").annotate(s=Sum(campo))
    return Coalesce(
        Subquery(somado.values("s"), output_field=DINHEIRO), Value(ZERO), output_field=DINHEIRO
    )


def com_saldo(clientes):
    """Põe em cada cliente quanto ele comprou fiado, quanto pagou e quanto deve.

    Duas subconsultas, e não um JOIN com Sum: com JOIN, cada compra se repetiria uma vez
    para cada pagamento e a soma sairia multiplicada.
    """
    compras = Venda.objects.filter(
        pagamento=Venda.Pagamento.FIADO, status=Venda.Status.FINALIZADA
    )
    return clientes.annotate(
        comprado=_soma(compras, "total"),
        pago=_soma(Recebimento.objects.all(), "valor"),
    ).annotate(deve=F("comprado") - F("pago"))


def a_receber():
    """Para o painel do dono: quanto a rua deve para o mercado, somando todo mundo."""
    saldos = com_saldo(Cliente.objects.all()).values_list("deve", flat=True)
    total = sum((Decimal(deve) for deve in saldos if deve > 0), ZERO)
    return Decimal(total).quantize(Decimal("0.01"))


def saldo(cliente):
    deve = com_saldo(Cliente.objects.filter(pk=cliente.pk)).values_list("deve", flat=True)[0]
    return Decimal(deve).quantize(Decimal("0.01"))


def preparar_fiado(operador, cliente):
    """Antes da venda fiado: confere quem vende e trava o cliente (select_for_update).

    A trava evita que duas vendas ao mesmo tempo passem do limite juntas.
    """
    if operador.papel == Usuario.Papel.TOTEM:
        raise PermissionDenied("O totem não vende fiado.")
    if cliente is None:
        raise ValidationError("Escolha o cliente do fiado.")
    cliente = Cliente.objects.select_for_update().get(pk=cliente.pk)
    if not cliente.ativo:
        raise ValidationError(f"{cliente} não compra mais fiado.")
    return cliente


def conferir_limite(cliente, valor):
    deve = saldo(cliente)
    if deve + valor > cliente.limite:
        livre = max(cliente.limite - deve, ZERO)
        raise ValidationError(
            f"Passa do limite de {cliente}: ele deve R$ {deve} e só pode mais R$ {livre}."
        )


@transaction.atomic
def receber(cliente, valor, forma, usuario):
    cliente = Cliente.objects.select_for_update().get(pk=cliente.pk)
    deve = saldo(cliente)
    if valor > deve:
        raise ValidationError(f"{cliente} deve só R$ {deve}.")

    turno = Turno.objects.filter(caixa=usuario, fechado_em__isnull=True).first()
    if (
        forma == Recebimento.Forma.DINHEIRO
        and usuario.papel == Usuario.Papel.CAIXA
        and turno is None
    ):
        raise ValidationError("Abra o caixa para receber em dinheiro.")

    return Recebimento.objects.create(
        cliente=cliente, valor=valor, forma=forma, recebido_por=usuario, turno=turno
    )


def extrato(cliente):
    """Compras e pagamentos juntos, do mais novo para o mais antigo."""
    linhas = [
        {
            "tipo": "compra",
            "id": venda.pk,
            "valor": venda.total,
            "quando": venda.criada_em,
            "descricao": f"Compra #{venda.pk} · {venda.operador.first_name}",
        }
        for venda in cliente.compras.filter(
            pagamento=Venda.Pagamento.FIADO, status=Venda.Status.FINALIZADA
        ).select_related("operador")
    ] + [
        {
            "tipo": "pagamento",
            "id": recebimento.pk,
            "valor": recebimento.valor,
            "quando": recebimento.criado_em,
            "descricao": (
                f"Pagou em {recebimento.get_forma_display().lower()}"
                f" · {recebimento.recebido_por.first_name}"
            ),
        }
        for recebimento in cliente.recebimentos.select_related("recebido_por")
    ]
    return sorted(linhas, key=lambda linha: linha["quando"], reverse=True)
