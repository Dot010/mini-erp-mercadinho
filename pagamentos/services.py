from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from estoque.models import Produto
from estoque.services import conferir_quantidade, texto_quantidade, valor_do_item
from vendas.models import Chamado
from vendas.services import (
    DESCONTO_MAXIMO,
    conferir_totem,
    dono_pelo_pin,
    registrar_venda,
    turno_aberto,
)

from .models import Pagamento
from .provedores import provedor, provedor_de

VALIDADE = {
    Pagamento.Forma.PIX: timedelta(minutes=5),  # o QR some se ninguém pagar
    Pagamento.Forma.CARTAO: timedelta(minutes=2),  # tempo de aproximar na maquininha
}


@transaction.atomic
def iniciar_pagamento(
    operador, forma, itens, chamado=None, desconto=Decimal("0.00"), pin_dono="", cpf=""
):
    """Confere tudo o que dá para conferir antes de cobrar e cria a cobrança.

    Nada sai do estoque ainda: a venda só nasce quando o pagamento for aprovado.
    """
    conferir_totem(operador, itens, chamado, marcar=False)

    subtotal = Decimal("0.00")
    for produto, quantidade in itens:
        if not produto.ativo:
            raise ValidationError(f"{produto} não está à venda.")
        conferir_quantidade(produto, quantidade)
        if quantidade > produto.estoque:
            raise ValidationError(f"{produto} não tem {texto_quantidade(quantidade)} no estoque.")
        subtotal += valor_do_item(produto.preco, quantidade)

    autorizou = None
    if desconto:
        if operador.papel == "totem":
            raise PermissionDenied("O totem não dá desconto.")
        autorizou = dono_pelo_pin(pin_dono)
        if autorizou is None:
            raise PermissionDenied("PIN do dono inválido. O desconto precisa da autorização dele.")
        if desconto > subtotal * DESCONTO_MAXIMO:
            raise ValidationError("O desconto pode ser de no máximo 30% da compra.")

    quem = provedor(forma)
    pagamento = Pagamento.objects.create(
        operador=operador,
        forma=forma,
        valor=subtotal - desconto,
        pedido={
            # Decimal não cabe em JSON: vai como texto ("0.350") e volta como Decimal.
            "itens": [{"produto": p.codigo_barras, "quantidade": str(q)} for p, q in itens],
            "chamado": chamado.pk if chamado else None,
        },
        desconto=desconto,
        desconto_autorizado_por=autorizou,
        cpf=cpf,
        provedor=quem.nome,
        expira_em=timezone.now() + VALIDADE[forma],
    )
    # Salva antes de cobrar: o provedor recebe o número (pk) como referência.
    # Se a cobrança falhar, o atomic desfaz este save também.
    cobranca = quem.criar_cobranca(pagamento)
    pagamento.id_externo = cobranca["id_externo"]
    pagamento.qr_code = cobranca["qr_code"]
    pagamento.save(update_fields=["id_externo", "qr_code"])
    return pagamento


def sincronizar(pagamento):
    """Pergunta ao provedor de verdade se já pagou (para quando o aviso atrasar).

    Nunca confiamos no corpo do webhook: o status sempre vem da API do provedor.
    """
    if pagamento.provedor == "simulado" or pagamento.status != Pagamento.Status.PENDENTE:
        return pagamento
    status = provedor_de(pagamento).consultar(pagamento)
    if status == Pagamento.Status.APROVADO:
        return aprovar(pagamento)
    if status in (Pagamento.Status.RECUSADO, Pagamento.Status.CANCELADO):
        return recusar(pagamento, "O banco recusou o Pix.")
    return pagamento


def atualizar(pagamento):
    """O QR passou do prazo? Vira expirado na hora em que alguém olhar."""
    if pagamento.vencido:
        pagamento.status = Pagamento.Status.EXPIRADO
        pagamento.save(update_fields=["status"])
    return pagamento


@transaction.atomic
def aprovar(pagamento):
    """O banco avisou que pagou: agora a venda nasce e o estoque baixa.

    Idempotente: se o aviso chegar duas vezes, a segunda não faz nada.
    """
    pagamento = Pagamento.objects.select_for_update().get(pk=pagamento.pk)
    if pagamento.status == Pagamento.Status.APROVADO:
        return pagamento
    atualizar(pagamento)
    if pagamento.status != Pagamento.Status.PENDENTE:
        raise ValidationError(f"Este pagamento está {pagamento.get_status_display().lower()}.")

    codigos = [item["produto"] for item in pagamento.pedido["itens"]]
    produtos = {p.codigo_barras: p for p in Produto.objects.filter(codigo_barras__in=codigos)}
    itens = [
        (produtos[i["produto"]], Decimal(str(i["quantidade"]))) for i in pagamento.pedido["itens"]
    ]
    chamado = pagamento.pedido.get("chamado")

    try:
        # Um savepoint: se a venda falhar (ex.: o estoque acabou nesse meio tempo),
        # só ela é desfeita, e o pagamento ainda é marcado como recusado.
        with transaction.atomic():
            venda = registrar_venda(
                pagamento.operador,
                itens,
                pagamento.forma,
                chamado=Chamado.objects.get(pk=chamado) if chamado else None,
                desconto=pagamento.desconto,
                desconto_autorizado_por=pagamento.desconto_autorizado_por,
                turno=turno_aberto(pagamento.operador),
                cpf=pagamento.cpf,
            )
    except ValidationError as erro:
        pagamento.status = Pagamento.Status.RECUSADO
        pagamento.motivo = f"Não deu para fechar a venda: {erro.messages[0]}"[:200]
        pagamento.save(update_fields=["status", "motivo"])
        return pagamento

    pagamento.venda = venda
    pagamento.status = Pagamento.Status.APROVADO
    pagamento.save(update_fields=["venda", "status"])
    return pagamento


def recusar(pagamento, motivo):
    _so_pendente(pagamento)
    pagamento.status = Pagamento.Status.RECUSADO
    pagamento.motivo = motivo[:200]
    pagamento.save(update_fields=["status", "motivo"])
    return pagamento


def cancelar(pagamento):
    _so_pendente(pagamento)
    pagamento.status = Pagamento.Status.CANCELADO
    pagamento.save(update_fields=["status"])
    return pagamento


def _so_pendente(pagamento):
    atualizar(pagamento)
    if pagamento.status != Pagamento.Status.PENDENTE:
        raise ValidationError(f"Este pagamento está {pagamento.get_status_display().lower()}.")
