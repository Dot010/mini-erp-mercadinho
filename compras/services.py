from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from estoque.models import Movimentacao, Produto
from estoque.services import registrar_movimentacao

from .models import Fornecedor, NotaFiscal, cnpj_valido

MARGEM_SUGERIDA = Decimal("1.30")  # produto novo nasce com preço = custo + 30%


def preco_sugerido(custo):
    return (custo * MARGEM_SUGERIDA).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _conferir(nota):
    if not cnpj_valido(nota.cnpj):
        raise ValidationError("O CNPJ do fornecedor na nota é inválido.")
    for item in nota.itens:
        if not item.codigo.isdigit():
            raise ValidationError(f"{item.nome}: o item não tem código de barras na nota.")


def previa(nota):
    """O que vai acontecer se a nota for importada. Não grava nada."""
    _conferir(nota)
    produtos = {p.codigo_barras: p for p in Produto.objects.filter(
        codigo_barras__in=[item.codigo for item in nota.itens]
    )}
    return {
        "chave": nota.chave,
        "numero": nota.numero,
        "total": str(nota.total),
        "ja_importada": NotaFiscal.objects.filter(chave=nota.chave).exists(),
        "fornecedor": {
            "cnpj": nota.cnpj,
            "nome": nota.fornecedor,
            "cadastrado": Fornecedor.objects.filter(cnpj=nota.cnpj).exists(),
        },
        "itens": [
            {
                "codigo": item.codigo,
                "nome": item.nome,
                "quantidade": item.quantidade,
                "custo_unitario": str(item.custo_unitario),
                "produto": (
                    {"id": p.id, "nome": p.nome, "custo_atual": str(p.custo)}
                    if (p := produtos.get(item.codigo))
                    else None
                ),
                "preco_sugerido": (
                    None if item.codigo in produtos else str(preco_sugerido(item.custo_unitario))
                ),
            }
            for item in nota.itens
        ],
    }


@transaction.atomic
def importar(nota, usuario):
    """Dá entrada em todos os itens da nota. Tudo ou nada."""
    _conferir(nota)
    if NotaFiscal.objects.filter(chave=nota.chave).exists():
        raise ValidationError(f"A NF {nota.numero} já foi importada.")

    fornecedor, _ = Fornecedor.objects.get_or_create(
        cnpj=nota.cnpj, defaults={"nome": nota.fornecedor}
    )
    novos = 0
    for item in nota.itens:
        produto = Produto.objects.filter(codigo_barras=item.codigo).first()
        if produto is None:
            produto = Produto.objects.create(
                nome=item.nome,
                codigo_barras=item.codigo,
                custo=item.custo_unitario,
                preco=preco_sugerido(item.custo_unitario),
            )
            novos += 1
        else:
            # O custo do produto passa a ser o da compra mais recente.
            Produto.objects.filter(pk=produto.pk).update(custo=item.custo_unitario)
        registrar_movimentacao(
            produto,
            Movimentacao.Tipo.ENTRADA,
            item.quantidade,
            usuario,
            motivo=f"NF {nota.numero} · {fornecedor.nome}"[:200],
        )

    return NotaFiscal.objects.create(
        chave=nota.chave,
        numero=nota.numero,
        fornecedor=fornecedor,
        total=nota.total,
        importada_por=usuario,
    ), novos
