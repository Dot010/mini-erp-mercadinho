"""Ler o XML de uma NF-e de compra.

Usa o defusedxml, e não o xml do Python direto: um XML pode trazer "armadilhas"
(entidades que se multiplicam até travar o servidor, ou que leem arquivos do
servidor). O defusedxml recusa esses truques.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from django.core.exceptions import ValidationError

NS = {"nfe": "http://www.portalfiscal.inf.br/nfe"}
TAMANHO_MAXIMO = 1024 * 1024  # 1 MB: uma NF-e de verdade tem poucos KB


@dataclass
class ItemNota:
    codigo: str  # cEAN, o código de barras
    nome: str
    quantidade: int
    custo_unitario: Decimal


@dataclass
class Nota:
    chave: str
    numero: str
    cnpj: str
    fornecedor: str
    total: Decimal
    itens: list[ItemNota]


def _texto(no, caminho):
    achado = no.find(caminho, NS)
    if achado is None or not (achado.text or "").strip():
        raise ValidationError(f"A nota não tem o campo {caminho.split(':')[-1]}.")
    return achado.text.strip()


def _decimal(texto):
    try:
        return Decimal(texto)
    except InvalidOperation as erro:
        raise ValidationError(f"Valor inválido na nota: {texto}.") from erro


def ler_nfe(conteudo: bytes) -> Nota:
    if len(conteudo) > TAMANHO_MAXIMO:
        raise ValidationError("Arquivo grande demais para uma NF-e (máximo 1 MB).")
    try:
        raiz = ElementTree.fromstring(conteudo, forbid_dtd=True)
    except (ElementTree.ParseError, DefusedXmlException) as erro:
        raise ValidationError("Não é um XML de NF-e válido.") from erro

    inf = raiz.find(".//nfe:infNFe", NS)
    if inf is None:
        raise ValidationError("Não é um XML de NF-e válido.")

    chave = (inf.get("Id") or "").removeprefix("NFe")
    if len(chave) != 44 or not chave.isdigit():
        raise ValidationError("A chave de acesso da nota é inválida.")

    itens = []
    for det in inf.findall("nfe:det", NS):
        prod = det.find("nfe:prod", NS)
        quantidade = _decimal(_texto(prod, "nfe:qCom"))
        if quantidade != quantidade.to_integral_value():
            raise ValidationError(
                f"{_texto(prod, 'nfe:xProd')}: quantidade com casas decimais "
                "(produtos por peso ainda não são aceitos)."
            )
        itens.append(
            ItemNota(
                codigo=_texto(prod, "nfe:cEAN"),
                nome=_texto(prod, "nfe:xProd")[:120],
                quantidade=int(quantidade),
                custo_unitario=_decimal(_texto(prod, "nfe:vUnCom")).quantize(Decimal("0.01")),
            )
        )
    if not itens:
        raise ValidationError("A nota não tem itens.")

    return Nota(
        chave=chave,
        numero=_texto(inf, "nfe:ide/nfe:nNF"),
        cnpj=_texto(inf, "nfe:emit/nfe:CNPJ"),
        fornecedor=_texto(inf, "nfe:emit/nfe:xNome")[:120],
        total=_decimal(_texto(inf, "nfe:total/nfe:ICMSTot/nfe:vNF")),
        itens=itens,
    )
