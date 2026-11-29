from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from contas.models import Usuario
from estoque.models import Movimentacao
from estoque.services import registrar_movimentacao
from fiado import services as fiado

from .models import Chamado, ItemVenda, Sangria, Turno, Venda

DESCONTO_MAXIMO = Decimal("0.30")  # 30% da compra


def dono_pelo_pin(pin):
    """O dono a quem pertence este PIN, ou None. Serve para autorizar desconto."""
    if not pin:
        return None
    for dono in Usuario.objects.filter(papel=Usuario.Papel.DONO, is_active=True).exclude(pin=""):
        if dono.confere_pin(pin):
            return dono
    return None


@transaction.atomic
def registrar_venda(
    operador,
    itens,
    pagamento,
    chamado=None,
    desconto=Decimal("0.00"),
    pin_dono="",
    recebido=None,
    turno=None,
    cpf="",
    desconto_autorizado_por=None,
    cliente=None,
):
    if not itens:
        raise ValidationError("A venda precisa de pelo menos um item.")
    conferir_totem(operador, itens, chamado)
    if pagamento == Venda.Pagamento.FIADO:
        cliente = fiado.preparar_fiado(operador, cliente)
    else:
        cliente = None  # cliente só importa no fiado

    autorizou = desconto_autorizado_por  # o pagamento já conferiu o PIN antes
    if desconto and autorizou is None:
        if operador.papel == Usuario.Papel.TOTEM:
            raise PermissionDenied("O totem não dá desconto.")
        autorizou = dono_pelo_pin(pin_dono)
        if autorizou is None:
            raise PermissionDenied("PIN do dono inválido. O desconto precisa da autorização dele.")

    venda = Venda.objects.create(
        operador=operador,
        pagamento=pagamento,
        turno=turno,
        desconto_autorizado_por=autorizou,
        cpf=cpf,
        cliente=cliente,
    )
    subtotal = Decimal("0.00")

    for produto, quantidade in itens:
        if not produto.ativo:
            raise ValidationError(f"{produto} não está à venda.")

        saida = registrar_movimentacao(
            produto,
            Movimentacao.Tipo.SAIDA,
            quantidade,
            operador,
            motivo=f"Venda #{venda.pk}",
        )
        item = ItemVenda.objects.create(
            venda=venda,
            produto=saida.produto,
            quantidade=quantidade,
            preco_unitario=saida.produto.preco,
            custo_unitario=saida.produto.custo,
        )
        subtotal += item.subtotal

    if desconto > subtotal * DESCONTO_MAXIMO:
        raise ValidationError("O desconto pode ser de no máximo 30% da compra.")
    total = subtotal - desconto
    if cliente:
        fiado.conferir_limite(cliente, total)

    if recebido is not None:
        if pagamento != Venda.Pagamento.DINHEIRO:
            raise ValidationError("O valor recebido só vale para pagamento em dinheiro.")
        if recebido < total:
            raise ValidationError("O valor recebido é menor que o total.")

    venda.total = total
    venda.desconto = desconto
    venda.recebido = recebido
    venda.save(update_fields=["total", "desconto", "recebido"])
    return venda


@transaction.atomic
def cancelar_venda(venda, usuario):
    if usuario.papel != Usuario.Papel.DONO:
        raise PermissionDenied("Só o dono pode cancelar uma venda.")

    venda = Venda.objects.select_for_update().get(pk=venda.pk)
    if venda.status == Venda.Status.CANCELADA:
        raise ValidationError("Esta venda já foi cancelada.")

    for item in venda.itens.all():
        registrar_movimentacao(
            item.produto,
            Movimentacao.Tipo.ENTRADA,
            item.quantidade,
            usuario,
            motivo=f"Cancelamento da venda #{venda.pk}",
        )

    venda.status = Venda.Status.CANCELADA
    venda.save(update_fields=["status"])
    return venda

@transaction.atomic
def abrir_chamado(totem, motivo):
    aberto = totem.chamados.filter(status=Chamado.Status.ABERTO).first()
    if aberto:
        return aberto

    totem.chamados.filter(status=Chamado.Status.LIBERADO).update(
        status=Chamado.Status.USADO
    )
    return Chamado.objects.create(totem=totem, motivo=motivo)

@transaction.atomic
def liberar_chamado(chamado, funcionario):
    if funcionario.papel not in (Usuario.Papel.DONO, Usuario.Papel.CAIXA):
        raise PermissionDenied("Só o dono ou um caixa libera o totem.")


    chamado = Chamado.objects.select_for_update().get(pk=chamado.pk)
    if chamado.status != Chamado.Status.ABERTO:
        raise ValidationError("Este chamado já foi atendido.")

    chamado.status = Chamado.Status.LIBERADO
    chamado.liberado_por = funcionario
    chamado.liberado_em = timezone.now()
    chamado.save(update_fields=["status", "liberado_por", "liberado_em"])
    return chamado

@transaction.atomic
def cancelar_chamado(chamado, totem):
    """O cliente tirou o produto +18 do carrinho: o funcionário não precisa mais vir."""
    chamado = Chamado.objects.select_for_update().get(pk=chamado.pk)
    if chamado.totem_id != totem.pk:
        raise PermissionDenied("Este chamado é de outro totem.")
    if chamado.status != Chamado.Status.ABERTO:
        raise ValidationError("Só dá para cancelar um chamado aberto.")

    chamado.status = Chamado.Status.CANCELADO
    chamado.save(update_fields=["status"])
    return chamado


def conferir_totem(operador, itens, chamado, marcar=True):
    """No totem, produto +18 só passa com um chamado liberado para este totem.

    marcar=False só confere (usado ao gerar o Pix); a venda marca o chamado como usado.
    """
    if operador.papel != Usuario.Papel.TOTEM:
        return
    if not any(produto.restrito for produto, _ in itens):
        return
    if chamado is None:
        raise ValidationError("Tem produtos para maiores de 18 anos. Chame um atendente.")


    chamado = Chamado.objects.select_for_update().get(pk=chamado.pk)
    if chamado.totem_id != operador.pk or chamado.status != Chamado.Status.LIBERADO:
        raise ValidationError("Esse chamado não foi liberado para este totem.")
    if not marcar:
        return

    chamado.status = Chamado.Status.USADO
    chamado.save(update_fields=["status"])


# --- Turno do caixa ---------------------------------------------------------


def turno_aberto(usuario):
    return Turno.objects.filter(caixa=usuario, fechado_em__isnull=True).first()


def abrir_turno(caixa, fundo):
    if turno_aberto(caixa):
        raise ValidationError("Seu caixa já está aberto.")
    return Turno.objects.create(caixa=caixa, fundo=fundo)


def registrar_sangria(turno, valor, motivo=""):
    if turno.fechado_em:
        raise ValidationError("Este turno já foi fechado.")
    if valor > dinheiro_na_gaveta(turno):
        raise ValidationError("Não tem tudo isso de dinheiro na gaveta.")
    return Sangria.objects.create(turno=turno, valor=valor, motivo=motivo)


def dinheiro_na_gaveta(turno):
    """Fundo + vendas em dinheiro (as canceladas devolvem o dinheiro)
    + fiado recebido em dinheiro - sangrias."""
    vendas = turno.vendas.filter(
        pagamento=Venda.Pagamento.DINHEIRO, status=Venda.Status.FINALIZADA
    ).aggregate(total=Sum("total"))["total"] or Decimal("0.00")
    fiado_pago = turno.recebimentos_fiado.filter(forma="dinheiro").aggregate(
        total=Sum("valor")
    )["total"] or Decimal("0.00")
    sangrias = turno.sangrias.aggregate(total=Sum("valor"))["total"] or Decimal("0.00")
    # quantize: no SQLite, a soma volta com muitas casas (41.8000000...); dinheiro tem 2.
    return (turno.fundo + vendas + fiado_pago - sangrias).quantize(Decimal("0.01"))


@transaction.atomic
def fechar_turno(turno, contado):
    turno = Turno.objects.select_for_update().get(pk=turno.pk)
    if turno.fechado_em:
        raise ValidationError("Este turno já foi fechado.")
    turno.esperado = dinheiro_na_gaveta(turno)
    turno.contado = contado
    turno.fechado_em = timezone.now()
    turno.save(update_fields=["esperado", "contado", "fechado_em"])
    return turno
