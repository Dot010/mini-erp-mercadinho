"""Dados da demonstração: quem trabalha no mercadinho e o que tem na prateleira.

Usado pelo comando `popular_demo` (no seu PC) e pela rota que reseta a demo
todo dia (na Vercel). A regra mora num lugar só.
"""

import random
from collections import Counter
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.authtoken.models import Token

from compras.models import Fornecedor, NotaFiscal
from contas.models import Usuario
from estoque.models import Movimentacao, Produto
from estoque.services import registrar_movimentacao
from fiado.models import Cliente, Recebimento
from fiado.services import receber
from pagamentos.models import Pagamento
from relatorios.models import Relatorio
from vendas.models import Chamado, Sangria, Turno, Venda
from vendas.services import abrir_turno, registrar_venda, turno_aberto

SENHA_DEMO = "mercadinho-demo"
PIN_DEMO = "1234"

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
    # Por quilo: o preço é do kg e o estoque tem gramas. O código curto é interno.
    ("Banana prata", "200001", "6.98", "8.500", False),
    ("Queijo muçarela", "200002", "49.90", "3.200", False),
    ("Tomate", "200003", "8.99", "6.000", False),
]

# A caderneta da demo (telefones de mentira).
CLIENTES = [
    ("Dona Cida", "(11) 90000-0001", "200.00"),
    ("Seu Zé", "", "150.00"),
    ("Marcos da oficina", "(11) 90000-0003", "300.00"),
]
# Compras fiado: (dias atrás, hora, cliente, [(código, quantidade)])
FIADO = [
    (8, 10, "Dona Cida", [("7890000000001", 1), ("7890000000003", 1)]),
    (4, 17, "Seu Zé", [("7890000000001", 2), ("7890000000003", 1)]),
    (3, 9, "Dona Cida", [("7890000000005", 2)]),
]
# Pagamentos do fiado: (dias atrás, cliente, valor, forma)
PAGOS = [(2, "Dona Cida", "20.00", "pix")]

# Os detalhes de cada produto (custo, categoria...), pelo código de barras.
# A validade é em dias a partir de hoje: o leite sempre "vence esta semana" na demo.
DETALHES = {
    "7890000000001": {"custo": "21.50", "categoria": "mercearia", "validade": 180,
                      "descricao": "Tipo 1, pacote"},
    "7890000000002": {"custo": "6.10", "categoria": "mercearia", "validade": 120,
                      "descricao": "Carioca, tipo 1"},
    "7890000000003": {"custo": "5.60", "categoria": "mercearia", "validade": 240,
                      "descricao": "Garrafa PET"},
    "7890000000004": {"custo": "13.90", "categoria": "mercearia", "validade": 90,
                      "descricao": "Torrado e moído"},
    "7890000000005": {"custo": "3.80", "categoria": "laticinios", "validade": 5,
                      "descricao": "Caixinha UHT", "unidade": "l"},
    "7890000000006": {"custo": "3.20", "categoria": "bebidas", "validade": 150,
                      "descricao": "Pilsen, lata 350 ml"},
    "200001": {"custo": "4.20", "categoria": "hortifruti", "unidade": "kg",
               "codigo_balanca": "00001", "estoque_minimo": "2", "descricao": "Preço do quilo"},
    "200002": {"custo": "34.00", "categoria": "laticinios", "unidade": "kg", "validade": 20,
               "codigo_balanca": "00002", "estoque_minimo": "1", "descricao": "Fatiado na hora"},
    "200003": {"custo": "5.50", "categoria": "hortifruti", "unidade": "kg",
               "codigo_balanca": "00003", "estoque_minimo": "2", "descricao": "Preço do quilo"},
}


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
            usuario.definir_pin(PIN_DEMO)
            # Na demo o dono NÃO é admin: a senha é pública no README.
            eh_admin = papel == Usuario.Papel.DONO and settings.DEBUG
            usuario.is_staff = eh_admin
            usuario.is_superuser = eh_admin
            usuario.save()
        if papel == Usuario.Papel.DONO:
            dono = usuario

    # A Bia já começa com o caixa aberto, para quem testa a demo poder vender na hora.
    bia = Usuario.objects.get(email="bia@mercadinho.com")
    if turno_aberto(bia) is None:
        abrir_turno(bia, Decimal("100.00"))

    for nome, codigo, preco, quantidade, restrito in PRODUTOS:
        detalhes = dict(DETALHES.get(codigo, {}))
        dias = detalhes.pop("validade", None)
        if dias is not None:
            detalhes["validade"] = timezone.localdate() + timedelta(days=dias)
        for campo in ("custo", "estoque_minimo"):
            if campo in detalhes:
                detalhes[campo] = Decimal(detalhes[campo])
        produto, criado = Produto.objects.get_or_create(
            codigo_barras=codigo,
            defaults={"nome": nome, "preco": Decimal(preco), "restrito": restrito, **detalhes},
        )
        if criado and quantidade:
            registrar_movimentacao(
                produto,
                Movimentacao.Tipo.ENTRADA,
                Decimal(quantidade),
                dono,
                motivo="Estoque inicial",
            )

    for nome, telefone, limite in CLIENTES:
        Cliente.objects.get_or_create(
            nome=nome, defaults={"telefone": telefone, "limite": Decimal(limite)}
        )


def _quando(dia, hora, minuto):
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


@transaction.atomic
def criar_historico(dias=30, semente=7):
    """Vendas dos últimos dias, para o painel e os relatórios da demo não ficarem vazios.

    A semente fixa faz o "sorteio" sair sempre igual: a demo é a mesma todo dia.
    Antes das vendas entra uma compra do mês com o total vendido, então o
    estoque final continua igual ao da lista PRODUTOS.
    """
    sorteio = random.Random(semente)
    bia = Usuario.objects.get(email="bia@mercadinho.com")
    dono = Usuario.objects.get(email="dono@mercadinho.com")
    # Só os produtos por unidade entram no sorteio (o histórico fica igual ao de antes).
    produtos = list(Produto.objects.exclude(unidade="kg").order_by("codigo_barras"))
    hoje = timezone.localdate()

    plano = []
    for atras in range(dias, 0, -1):  # até ontem: o "hoje" fica para quem testa a demo
        dia = hoje - timedelta(days=atras)
        for _ in range(sorteio.randint(4, 9)):
            escolhidos = sorteio.sample(produtos, k=sorteio.randint(1, 3))
            itens = [(produto, sorteio.randint(1, 3)) for produto in escolhidos]
            quando = _quando(dia, sorteio.randint(8, 19), sorteio.randint(0, 59))
            pagamento = sorteio.choice(["pix", "pix", "cartao", "dinheiro"])
            plano.append((quando, itens, pagamento, None))

    for atras, hora, nome, compras in FIADO:
        cliente = Cliente.objects.get(nome=nome)
        itens = [(Produto.objects.get(codigo_barras=c), q) for c, q in compras]
        plano.append((_quando(hoje - timedelta(days=atras), hora, 0), itens, "fiado", cliente))
    plano.sort(key=lambda venda: venda[0])

    vendido = Counter()
    for _, itens, _, _ in plano:
        for produto, quantidade in itens:
            vendido[produto.pk] += quantidade

    # A compra do mês (e o estoque inicial) entram às 7h do primeiro dia, antes das vendas.
    compra = _quando(hoje - timedelta(days=dias), 7, 0)
    Movimentacao.objects.filter(motivo="Estoque inicial").update(criado_em=compra)
    for produto in produtos:
        if vendido[produto.pk]:
            entrada = registrar_movimentacao(
                produto, Movimentacao.Tipo.ENTRADA, vendido[produto.pk], dono,
                motivo="Compra do mês",
            )
            Movimentacao.objects.filter(pk=entrada.pk).update(criado_em=compra)

    for quando, itens, pagamento, cliente in plano:
        venda = registrar_venda(bia, itens, pagamento, cliente=cliente)
        # auto_now_add não deixa escolher a data na criação: corrigimos depois.
        Venda.objects.filter(pk=venda.pk).update(criada_em=quando)
        Movimentacao.objects.filter(motivo=f"Venda #{venda.pk}").update(criado_em=quando)

    for atras, nome, valor, forma in PAGOS:
        pago = receber(Cliente.objects.get(nome=nome), Decimal(valor), forma, dono)
        quando = _quando(hoje - timedelta(days=atras), 11, 0)
        Recebimento.objects.filter(pk=pago.pk).update(criado_em=quando)


@transaction.atomic
def resetar(senha):
    """Volta a demo ao começo: apaga o que os visitantes fizeram e popula de novo.

    A ordem importa: quem aponta para o produto (venda, movimentação) com
    PROTECT precisa sair antes dele.
    """
    Relatorio.objects.all().delete()
    NotaFiscal.objects.all().delete()
    Fornecedor.objects.all().delete()
    Pagamento.objects.all().delete()  # aponta para a venda: sai antes dela
    Recebimento.objects.all().delete()  # aponta para o cliente e o turno
    Venda.objects.all().delete()  # os itens vão junto (CASCADE)
    Cliente.objects.all().delete()
    Sangria.objects.all().delete()
    Turno.objects.all().delete()
    Chamado.objects.all().delete()
    Movimentacao.objects.all().delete()
    Produto.objects.all().delete()
    Token.objects.all().delete()  # todo mundo precisa entrar de novo
    # Quem os visitantes cadastraram pela tela da equipe também sai.
    Usuario.objects.exclude(email__in=[email for email, _, _ in EQUIPE]).delete()

    for usuario in Usuario.objects.filter(email__in=[email for email, _, _ in EQUIPE]):
        usuario.set_password(senha)
        usuario.definir_pin(PIN_DEMO)
        usuario.is_active = True
        usuario.tentativas_erradas = 0
        usuario.bloqueado_ate = None
        usuario.save()

    popular(senha)
    criar_historico()
