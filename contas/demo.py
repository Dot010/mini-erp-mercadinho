"""Dados da demonstração: quem trabalha no mercadinho e o que tem na prateleira.

Usado pelo comando `popular_demo` (no seu PC) e pela rota que reseta a demo
todo dia (na Vercel). A regra mora num lugar só.
"""

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from rest_framework.authtoken.models import Token

from contas.models import Usuario
from estoque.models import Movimentacao, Produto
from estoque.services import registrar_movimentacao
from relatorios.models import Relatorio
from vendas.models import Chamado, Venda

SENHA_DEMO = "mercadinho-demo"

EQUIPE = [
    ("dono@mercadinho.com", "Jonathan", Usuario.Papel.DONO),
    ("bia@mercadinho.com", "Bia", Usuario.Papel.CAIXA),
    ("carlos@mercadinho.com", "Carlos", Usuario.Papel.ESTOQUISTA),
    ("totem@mercadinho.com", "Totem 1", Usuario.Papel.TOTEM),
]

PRODUTOS = [
    ("Arroz 5kg", "7890000000001", "27.90", 12, False),
    ("Feijão 1kg", "7890000000002", "8.49", 0, False),
    ("Óleo de soja 900ml", "7890000000003", "7.49", 4, False),
    ("Café 500g", "7890000000004", "18.90", 24, False),
    ("Leite integral 1L", "7890000000005", "5.29", 36, False),
    ("Cerveja lata 350ml", "7890000000006", "4.99", 48, True),
]


@transaction.atomic
def popular(senha):
    """Cria a equipe e os produtos que ainda não existem."""
    dono = None
    for email, nome, papel in EQUIPE:
        usuario, criado = Usuario.objects.get_or_create(
            email=email, defaults={"first_name": nome, "papel": papel}
        )
        if criado:
            usuario.set_password(senha)
            # Na demo o dono NÃO é admin: a senha é pública no README.
            eh_admin = papel == Usuario.Papel.DONO and settings.DEBUG
            usuario.is_staff = eh_admin
            usuario.is_superuser = eh_admin
            usuario.save()
        if papel == Usuario.Papel.DONO:
            dono = usuario

    for nome, codigo, preco, quantidade, restrito in PRODUTOS:
        produto, criado = Produto.objects.get_or_create(
            codigo_barras=codigo,
            defaults={"nome": nome, "preco": Decimal(preco), "restrito": restrito},
        )
        if criado and quantidade:
            registrar_movimentacao(
                produto,
                Movimentacao.Tipo.ENTRADA,
                quantidade,
                dono,
                motivo="Estoque inicial",
            )


@transaction.atomic
def resetar(senha):
    """Volta a demo ao começo: apaga o que os visitantes fizeram e popula de novo.

    A ordem importa: quem aponta para o produto (venda, movimentação) com
    PROTECT precisa sair antes dele.
    """
    Relatorio.objects.all().delete()
    Venda.objects.all().delete()  # os itens vão junto (CASCADE)
    Chamado.objects.all().delete()
    Movimentacao.objects.all().delete()
    Produto.objects.all().delete()
    Token.objects.all().delete()  # todo mundo precisa entrar de novo

    for usuario in Usuario.objects.filter(email__in=[email for email, _, _ in EQUIPE]):
        usuario.set_password(senha)
        usuario.is_active = True
        usuario.tentativas_erradas = 0
        usuario.bloqueado_ate = None
        usuario.save()

    popular(senha)
