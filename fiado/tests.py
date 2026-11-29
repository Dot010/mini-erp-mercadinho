from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from contas.models import Usuario
from estoque.models import Movimentacao, Produto
from estoque.services import registrar_movimentacao
from vendas.models import Venda
from vendas.services import (
    abrir_turno,
    cancelar_venda,
    dinheiro_na_gaveta,
    registrar_venda,
)

from .models import Cliente, Recebimento
from .services import a_receber, receber, saldo

SENHA = "Senha-forte-123"


class Base:
    def preparar(self):
        self.dono = Usuario.objects.create_user(
            email="dono@a.com", password=SENHA, first_name="Jonathan", papel=Usuario.Papel.DONO
        )
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA, first_name="Bia")
        self.totem = Usuario.objects.create_user(
            email="totem@a.com", password=SENHA, papel=Usuario.Papel.TOTEM
        )
        self.arroz = Produto.objects.create(
            nome="Arroz", codigo_barras="7890000000001", preco=Decimal("25.00")
        )
        registrar_movimentacao(self.arroz, Movimentacao.Tipo.ENTRADA, 50, self.dono)
        self.cida = Cliente.objects.create(nome="Dona Cida", limite=Decimal("100.00"))

    def fiado(self, quantidade=1, cliente=None, operador=None):
        return registrar_venda(
            operador or self.bia, [(self.arroz, quantidade)], "fiado", cliente=cliente or self.cida
        )


class FiadoTest(Base, TestCase):
    def setUp(self):
        self.preparar()

    def test_compra_fiado_aumenta_o_que_ele_deve(self):
        venda = self.fiado(2)

        self.assertEqual(venda.cliente, self.cida)
        self.assertEqual(saldo(self.cida), Decimal("50.00"))

    def test_nao_passa_do_limite(self):
        self.fiado(3)  # deve 75 de 100

        with self.assertRaisesMessage(ValidationError, "só pode mais R$ 25.00"):
            self.fiado(2)  # mais 50 passaria

        self.assertEqual(saldo(self.cida), Decimal("75.00"))
        self.assertEqual(Venda.objects.count(), 1)  # a venda recusada foi desfeita

    def test_fiado_sem_cliente_e_recusado(self):
        with self.assertRaisesMessage(ValidationError, "Escolha o cliente"):
            registrar_venda(self.bia, [(self.arroz, 1)], "fiado")

    def test_cliente_desativado_nao_compra(self):
        self.cida.ativo = False
        self.cida.save()

        with self.assertRaises(ValidationError):
            self.fiado()

    def test_totem_nao_vende_fiado(self):
        with self.assertRaises(PermissionDenied):
            self.fiado(operador=self.totem)

    def test_cliente_so_vale_no_fiado(self):
        venda = registrar_venda(self.bia, [(self.arroz, 1)], "pix", cliente=self.cida)

        self.assertIsNone(venda.cliente)
        self.assertEqual(saldo(self.cida), Decimal("0.00"))

    def test_pagar_parte_diminui_o_saldo(self):
        self.fiado(2)

        receber(self.cida, Decimal("20.00"), "pix", self.dono)

        self.assertEqual(saldo(self.cida), Decimal("30.00"))

    def test_nao_paga_mais_do_que_deve(self):
        self.fiado(1)

        with self.assertRaisesMessage(ValidationError, "deve só R$ 25.00"):
            receber(self.cida, Decimal("30.00"), "pix", self.dono)

    def test_venda_cancelada_sai_do_saldo(self):
        venda = self.fiado(2)

        cancelar_venda(venda, self.dono)

        self.assertEqual(saldo(self.cida), Decimal("0.00"))

    def test_fiado_recebido_em_dinheiro_entra_na_gaveta(self):
        turno = abrir_turno(self.bia, Decimal("100.00"))
        self.fiado(2)

        receber(self.cida, Decimal("50.00"), "dinheiro", self.bia)

        self.assertEqual(dinheiro_na_gaveta(turno), Decimal("150.00"))
        self.assertEqual(Recebimento.objects.get().turno, turno)

    def test_compra_fiado_nao_entra_na_gaveta(self):
        turno = abrir_turno(self.bia, Decimal("100.00"))
        registrar_venda(self.bia, [(self.arroz, 1)], "fiado", cliente=self.cida, turno=turno)

        self.assertEqual(dinheiro_na_gaveta(turno), Decimal("100.00"))

    def test_caixa_sem_turno_nao_recebe_em_dinheiro(self):
        self.fiado(1)

        with self.assertRaisesMessage(ValidationError, "Abra o caixa"):
            receber(self.cida, Decimal("10.00"), "dinheiro", self.bia)

    def test_saldo_nao_multiplica_com_varias_compras_e_pagamentos(self):
        # Com JOIN + Sum, 2 compras x 2 pagamentos dariam somas dobradas.
        self.fiado(1)
        self.fiado(1)
        receber(self.cida, Decimal("10.00"), "pix", self.dono)
        receber(self.cida, Decimal("5.00"), "pix", self.dono)

        self.assertEqual(saldo(self.cida), Decimal("35.00"))

    def test_a_receber_soma_so_quem_deve(self):
        ze = Cliente.objects.create(nome="Seu Zé", limite=Decimal("200.00"))
        self.fiado(2)
        self.fiado(1, cliente=ze)
        receber(ze, Decimal("25.00"), "pix", self.dono)

        self.assertEqual(a_receber(), Decimal("50.00"))


class FiadoAPITest(Base, APITestCase):
    def setUp(self):
        self.preparar()
        abrir_turno(self.bia, Decimal("100.00"))

    def test_caixa_vende_fiado_pela_api(self):
        self.client.force_authenticate(self.bia)
        corpo = {
            "pagamento": "fiado",
            "cliente": self.cida.pk,
            "itens": [{"produto": "7890000000001", "quantidade": 2}],
        }

        resposta = self.client.post(reverse("venda-list"), corpo, format="json")

        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resposta.data["cliente"], "Dona Cida")
        self.assertEqual(resposta.data["pagamento"], "fiado")

    def test_lista_mostra_quanto_cada_um_deve(self):
        self.fiado(2)
        self.client.force_authenticate(self.bia)

        resposta = self.client.get(reverse("cliente-list"), {"busca": "cida"})

        self.assertEqual(resposta.data[0]["deve"], "50.00")
        self.assertEqual(resposta.data[0]["disponivel"], "50.00")

    def test_so_o_dono_cadastra_e_muda_o_limite(self):
        self.client.force_authenticate(self.bia)
        corpo = {"nome": "Marcos", "limite": "300.00"}

        caixa = self.client.post(reverse("cliente-list"), corpo, format="json")
        muda = self.client.patch(
            reverse("cliente-detail", args=[self.cida.pk]), {"limite": "999.00"}, format="json"
        )
        self.client.force_authenticate(self.dono)
        dono = self.client.post(reverse("cliente-list"), corpo, format="json")

        self.assertEqual(caixa.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(muda.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(dono.status_code, status.HTTP_201_CREATED)
        self.assertEqual(dono.data["deve"], "0.00")

    def test_totem_nem_ve_a_caderneta(self):
        self.client.force_authenticate(self.totem)

        resposta = self.client.get(reverse("cliente-list"))

        self.assertEqual(resposta.status_code, status.HTTP_403_FORBIDDEN)

    def test_receber_e_extrato(self):
        self.fiado(2)
        self.client.force_authenticate(self.bia)

        resposta = self.client.post(
            reverse("cliente-receber", args=[self.cida.pk]),
            {"valor": "20.00", "forma": "dinheiro"},
            format="json",
        )
        extrato = self.client.get(reverse("cliente-extrato", args=[self.cida.pk]))

        self.assertEqual(resposta.data["deve"], "30.00")
        self.assertEqual([linha["tipo"] for linha in extrato.data], ["pagamento", "compra"])
        self.assertIn("Bia", extrato.data[0]["descricao"])

    def test_painel_mostra_o_fiado_a_receber(self):
        self.fiado(2)
        self.client.force_authenticate(self.dono)

        resposta = self.client.get(reverse("painel"))

        self.assertEqual(resposta.data["fiado_a_receber"], "50.00")
