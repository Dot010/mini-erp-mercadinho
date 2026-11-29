from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from contas.models import Usuario
from estoque.models import Movimentacao, Produto
from estoque.services import registrar_movimentacao, valor_do_item
from pagamentos.models import Pagamento
from pagamentos.services import aprovar, iniciar_pagamento
from relatorios.calculos import resumo
from vendas.services import abrir_turno, registrar_venda

SENHA = "Senha-forte-123"


def criar(nome, codigo, preco, unidade="un", balanca="", estoque=10, dono=None):
    produto = Produto.objects.create(
        nome=nome,
        codigo_barras=codigo,
        preco=Decimal(preco),
        unidade=unidade,
        codigo_balanca=balanca,
    )
    registrar_movimentacao(produto, Movimentacao.Tipo.ENTRADA, Decimal(estoque), dono)
    produto.refresh_from_db()
    return produto


class PesoTest(TestCase):
    def setUp(self):
        self.dono = Usuario.objects.create_user(
            email="dono@a.com", password=SENHA, papel=Usuario.Papel.DONO
        )
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        self.queijo = criar("Queijo", "2000000000017", "49.90", "kg", "00002", "2.000", self.dono)
        self.arroz = criar("Arroz", "7890000000001", "27.90", dono=self.dono)

    def test_conta_arredonda_no_centavo_como_a_balanca(self):
        # 0,357 kg x R$ 49,90 = 17,8143 -> 17,81
        self.assertEqual(valor_do_item(Decimal("49.90"), Decimal("0.357")), Decimal("17.81"))
        # 0,5 centavo sobe: 0,250 kg x R$ 6,98 = 1,745 -> 1,75
        self.assertEqual(valor_do_item(Decimal("6.98"), Decimal("0.250")), Decimal("1.75"))

    def test_venda_por_peso_baixa_gramas_do_estoque(self):
        venda = registrar_venda(self.bia, [(self.queijo, Decimal("0.357"))], "pix")

        self.queijo.refresh_from_db()
        self.assertEqual(self.queijo.estoque, Decimal("1.643"))
        self.assertEqual(venda.total, Decimal("17.81"))

    def test_produto_por_unidade_nao_aceita_quantidade_quebrada(self):
        with self.assertRaisesMessage(ValidationError, "número inteiro"):
            registrar_venda(self.bia, [(self.arroz, Decimal("1.5"))], "pix")

        self.arroz.refresh_from_db()
        self.assertEqual(self.arroz.estoque, 10)

    def test_entrada_de_estoque_tambem_confere(self):
        with self.assertRaises(ValidationError):
            registrar_movimentacao(self.arroz, Movimentacao.Tipo.ENTRADA, Decimal("0.5"), self.dono)

    def test_quantidade_zero_e_recusada(self):
        with self.assertRaises(ValidationError):
            registrar_movimentacao(self.queijo, Movimentacao.Tipo.SAIDA, Decimal("0"), self.dono)

    def test_pix_com_produto_por_peso_guarda_a_quantidade_certinha(self):
        pagamento = iniciar_pagamento(self.bia, "pix", [(self.queijo, Decimal("0.357"))])
        self.assertEqual(pagamento.valor, Decimal("17.81"))
        self.assertEqual(pagamento.pedido["itens"][0]["quantidade"], "0.357")

        pagamento = aprovar(Pagamento.objects.get(pk=pagamento.pk))

        self.assertEqual(pagamento.venda.total, Decimal("17.81"))
        self.queijo.refresh_from_db()
        self.assertEqual(self.queijo.estoque, Decimal("1.643"))

    def test_relatorio_soma_os_quilos(self):
        registrar_venda(self.bia, [(self.queijo, Decimal("0.350")), (self.arroz, 2)], "pix")
        registrar_venda(self.bia, [(self.queijo, Decimal("0.400"))], "pix")

        hoje = timezone.localdate()
        dados = resumo(hoje, hoje)
        queijo = next(i for i in dados["mais_vendidos"] if i["nome"] == "Queijo")
        arroz = next(i for i in dados["mais_vendidos"] if i["nome"] == "Arroz")

        self.assertEqual(queijo, {"nome": "Queijo", "unidade": "kg", "quantidade": 0.75})
        self.assertEqual(arroz["quantidade"], 2)


class PesoAPITest(APITestCase):
    def setUp(self):
        self.dono = Usuario.objects.create_user(
            email="dono@a.com", password=SENHA, papel=Usuario.Papel.DONO
        )
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        abrir_turno(self.bia, Decimal("100.00"))
        self.queijo = criar("Queijo", "2000000000017", "49.90", "kg", "00002", "2.000", self.dono)
        self.arroz = criar("Arroz", "7890000000001", "27.90", dono=self.dono)

    def test_acha_o_produto_pelo_codigo_da_balanca(self):
        self.client.force_authenticate(self.bia)

        resposta = self.client.get(reverse("produto-list"), {"balanca": "00002"})

        self.assertEqual([p["nome"] for p in resposta.data], ["Queijo"])
        self.assertEqual(resposta.data[0]["estoque"], 2)
        self.assertEqual(resposta.data[0]["codigo_balanca"], "00002")

    def test_quantidade_vai_como_numero_e_preco_como_texto(self):
        self.client.force_authenticate(self.bia)
        corpo = {"pagamento": "pix", "itens": [{"produto": "2000000000017", "quantidade": 0.357}]}

        resposta = self.client.post(reverse("venda-list"), corpo, format="json")

        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resposta.data["total"], "17.81")
        item = resposta.json()["itens"][0]
        self.assertEqual(item["quantidade"], 0.357)
        self.assertEqual(item["unidade"], "kg")
        self.assertEqual(item["subtotal"], "17.81")

    def test_quantidade_quebrada_de_produto_por_unidade_da_400(self):
        self.client.force_authenticate(self.bia)
        corpo = {"pagamento": "pix", "itens": [{"produto": "7890000000001", "quantidade": 1.5}]}

        resposta = self.client.post(reverse("venda-list"), corpo, format="json")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_codigo_da_balanca_so_em_produto_por_kg(self):
        self.client.force_authenticate(self.dono)

        resposta = self.client.patch(
            reverse("produto-detail", args=[self.arroz.pk]), {"codigo_balanca": "00009"}
        )

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_dois_produtos_nao_dividem_o_codigo_da_balanca(self):
        self.client.force_authenticate(self.dono)
        corpo = {
            "nome": "Mortadela",
            "codigo_barras": "2000000000024",
            "preco": "29.90",
            "unidade": "kg",
            "codigo_balanca": "00002",
        }

        resposta = self.client.post(reverse("produto-list"), corpo, format="json")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_entrada_de_estoque_em_kg(self):
        estoquista = Usuario.objects.create_user(
            email="e@a.com", password=SENHA, papel=Usuario.Papel.ESTOQUISTA
        )
        self.client.force_authenticate(estoquista)
        corpo = {"produto": self.queijo.pk, "tipo": "entrada", "quantidade": "1.250"}

        resposta = self.client.post(reverse("movimentacao-list"), corpo, format="json")

        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)
        self.queijo.refresh_from_db()
        self.assertEqual(self.queijo.estoque, Decimal("3.250"))
