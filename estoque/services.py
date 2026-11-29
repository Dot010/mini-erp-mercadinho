from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Movimentacao, Produto

CENTAVO = Decimal("0.01")


def valor_do_item(preco, quantidade):
    """Preço x quantidade, arredondado no centavo como a balança faz (0,5 sobe).

    Ex.: 0,357 kg de queijo a R$ 49,90 = 17,8143 -> R$ 17,81.
    """
    return (preco * Decimal(quantidade)).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def texto_quantidade(quantidade):
    """10.000 -> "10"; 0.350 -> "0,35". Para as mensagens de erro."""
    return f"{Decimal(quantidade).normalize():f}".replace(".", ",")


def conferir_quantidade(produto, quantidade):
    """Por kg aceita gramas (0,350); por unidade, caixa ou litro só aceita inteiro."""
    quantidade = Decimal(quantidade)
    if quantidade <= 0:
        raise ValidationError("A quantidade precisa ser maior que zero.")
    if not produto.por_peso and quantidade != quantidade.to_integral_value():
        raise ValidationError(
            f"{produto} é vendido por {produto.get_unidade_display()}: "
            "a quantidade precisa ser um número inteiro."
        )
    return quantidade


@transaction.atomic
def registrar_movimentacao(produto, tipo, quantidade, usuario, motivo=""):
    produto = Produto.objects.select_for_update().get(pk=produto.pk)
    quantidade = conferir_quantidade(produto, quantidade)

    if tipo == Movimentacao.Tipo.SAIDA:
        if quantidade > produto.estoque:
            raise ValidationError(f"Só tem {texto_quantidade(produto.estoque)} no estoque.")
        produto.estoque -= quantidade
    else:
        produto.estoque += quantidade

    produto.save(update_fields=["estoque"])

    return Movimentacao.objects.create(
        produto=produto,
        tipo=tipo,
        quantidade=quantidade,
        usuario=usuario,
        motivo=motivo,
    )