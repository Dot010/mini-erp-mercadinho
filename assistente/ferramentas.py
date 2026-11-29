"""As únicas coisas que a IA pode fazer: ler. Nenhuma ferramenta muda o banco."""

from datetime import date, timedelta
from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Q, Sum

from estoque.models import Produto
from fiado.models import Cliente
from fiado.services import com_saldo
from relatorios.calculos import quantidade, resumo
from vendas.models import ItemVenda, Venda

from .ia import Ferramenta

PERIODO = {
    "properties": {
        "de": {"type": "string", "description": "Primeiro dia, AAAA-MM-DD"},
        "ate": {"type": "string", "description": "Último dia, AAAA-MM-DD"},
    },
    "required": ["de", "ate"],
}


def _periodo(de, ate):
    inicio, fim = date.fromisoformat(de), date.fromisoformat(ate)
    if fim < inicio or fim - inicio > timedelta(days=366):
        raise ValueError("Período inválido: no máximo 1 ano, e o fim depois do começo.")
    return inicio, fim


def resumo_de_vendas(de, ate):
    dados = resumo(*_periodo(de, ate))
    dados.pop("por_dia", None)  # menos texto = pergunta mais barata
    return dados


def vendas_de_produto(busca, de, ate):
    inicio, fim = _periodo(de, ate)
    valor = ExpressionWrapper(
        F("preco_unitario") * F("quantidade"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )
    linhas = (
        ItemVenda.objects.filter(
            venda__status=Venda.Status.FINALIZADA,
            venda__criada_em__date__range=(inicio, fim),
            produto__nome__icontains=busca,
        )
        .values("produto__nome", "produto__unidade")
        .annotate(vendido=Sum("quantidade"), total=Sum(valor))
        .order_by("-total")
    )
    return [
        {
            "produto": linha["produto__nome"],
            "unidade": linha["produto__unidade"],
            "quantidade": quantidade(linha["vendido"]),
            "total": str(Decimal(linha["total"]).quantize(Decimal("0.01"))),
        }
        for linha in linhas
    ]


def estoque(busca=""):
    produtos = Produto.objects.filter(ativo=True, nome__icontains=busca)[:20]
    return [
        {
            "nome": p.nome,
            "estoque": quantidade(p.estoque),
            "minimo": quantidade(p.estoque_minimo),
            "unidade": p.unidade,
            "preco": str(p.preco),
            "validade": p.validade.isoformat() if p.validade else None,
        }
        for p in produtos
    ]


def quem_deve():
    clientes = com_saldo(Cliente.objects.all()).filter(deve__gt=0).order_by("-deve")
    return [
        {
            "nome": c.nome,
            "deve": str(Decimal(c.deve).quantize(Decimal("0.01"))),
            "limite": str(c.limite),
        }
        for c in clientes
    ]


FERRAMENTAS_DONO = [
    Ferramenta(
        "resumo_de_vendas",
        "Total vendido, número de vendas, ticket médio, lucro, formas de pagamento e "
        "mais vendidos num período.",
        PERIODO,
        resumo_de_vendas,
    ),
    Ferramenta(
        "vendas_de_produto",
        "Quanto foi vendido (quantidade e R$) dos produtos cujo nome contém a busca.",
        {
            "properties": {
                "busca": {"type": "string", "description": "Parte do nome, ex.: cerveja"},
                **PERIODO["properties"],
            },
            "required": ["busca", "de", "ate"],
        },
        vendas_de_produto,
    ),
    Ferramenta(
        "estoque",
        "Estoque atual, mínimo, preço e validade dos produtos (busca vazia = todos).",
        {"properties": {"busca": {"type": "string"}}},
        estoque,
    ),
    Ferramenta("quem_deve", "Clientes do fiado que estão devendo.", {"properties": {}}, quem_deve),
]


def buscar_produtos(termo):
    termo = termo.strip()[:40]
    if not termo:
        return []
    produtos = Produto.objects.filter(ativo=True).filter(
        Q(nome__icontains=termo) | Q(descricao__icontains=termo) | Q(categoria__icontains=termo)
    )[:10]
    return [
        {
            "id": p.pk,
            "nome": p.nome,
            "descricao": p.descricao,
            "preco": str(p.preco),
            "unidade": p.unidade,
        }
        for p in produtos
    ]


def ferramentas_do_totem(sugestao):
    """A ferramenta "sugerir" só guarda os ids: quem confere e busca no banco é a view."""

    def sugerir(ids, mensagem=""):
        sugestao["ids"] = [int(i) for i in ids][:3]
        sugestao["mensagem"] = str(mensagem)[:200]
        return {"ok": True}

    return [
        Ferramenta(
            "buscar_produtos",
            "Procura produtos à venda pelo nome, descrição ou categoria. Uma palavra por vez.",
            {"properties": {"termo": {"type": "string"}}, "required": ["termo"]},
            buscar_produtos,
        ),
        Ferramenta(
            "sugerir",
            "Mostra ao cliente até 3 produtos encontrados (pelos ids) e uma frase curta.",
            {
                "properties": {
                    "ids": {"type": "array", "items": {"type": "integer"}},
                    "mensagem": {"type": "string"},
                },
                "required": ["ids", "mensagem"],
            },
            sugerir,
        ),
    ]
