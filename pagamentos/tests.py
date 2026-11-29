from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from contas.models import Usuario
from estoque.models import Movimentacao, Produto
from estoque.services import registrar_movimentacao
from vendas.models import Venda
from vendas.services import abrir_turno

from .models import Pagamento
from .provedores import crc16, pix_copia_e_cola
from .services import aprovar

SENHA = "Senha-forte-123"
CPF_VALIDO = "52998224725"


class PixTest(TestCase):
    def test_crc16_bate_com_o_valor_conhecido(self):
        # "123456789" é o teste padrão do CRC16-CCITT: o resultado tem que ser 29B1.
        self.assertEqual(crc16("123456789"), "29B1")

    def test_copia_e_cola_tem_valor_e_termina_no_crc(self):
        texto = pix_copia_e_cola(Decimal("12.50"), "abc", "a@b.com", "LOJA", "SAO PAULO")

        self.assertTrue(texto.startswith("000201"))
        self.assertIn("540512.50", texto)
        self.assertEqual(texto[-4:], crc16(texto[:-4]))


class PagamentoAPITest(APITestCase):
    def setUp(self):
        cache.clear()
        self.dono = Usuario.objects.create_user(
            email="dono@a.com", password=SENHA, papel=Usuario.Papel.DONO
        )
        self.dono.definir_pin("4321")
        self.dono.save()
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        self.carla = Usuario.objects.create_user(email="carla@a.com", password=SENHA)
        self.totem = Usuario.objects.create_user(
            email="totem@a.com", password=SENHA, papel=Usuario.Papel.TOTEM
        )
        for caixa in (self.bia, self.carla):
            abrir_turno(caixa, Decimal("100.00"))
        self.arroz = self.produto("Arroz 5kg", "7890000000001", "27.90")
        self.cerveja = self.produto("Cerveja lata", "7890000000007", "4.99", restrito=True)
        self.client.force_authenticate(self.bia)

    def produto(self, nome, codigo, preco, restrito=False):
        produto = Produto.objects.create(
            nome=nome, codigo_barras=codigo, preco=Decimal(preco), restrito=restrito
        )
        registrar_movimentacao(produto, Movimentacao.Tipo.ENTRADA, 10, self.dono)
        return produto

    def estoque(self, produto):
        produto.refresh_from_db()
        return produto.estoque

    def cobrar(self, forma="pix", codigo="7890000000001", quantidade=2, **extra):
        corpo = {
            "pagamento": forma,
            "itens": [{"produto": codigo, "quantidade": quantidade}],
            **extra,
        }
        return self.client.post(reverse("pagamento-list"), corpo, format="json")

    def simular(self, pagamento_id, resultado):
        return self.client.post(
            reverse("pagamento-simular", args=[pagamento_id]),
            {"resultado": resultado},
            format="json",
        )

    def test_pix_gera_qr_e_fica_pendente_sem_mexer_no_estoque(self):
        resposta = self.cobrar()

        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resposta.data["status"], "pendente")
        self.assertEqual(resposta.data["valor"], "55.80")
        self.assertTrue(resposta.data["qr_code"].startswith("000201"))
        self.assertTrue(resposta.data["simulado"])
        self.assertEqual(self.estoque(self.arroz), 10)
        self.assertFalse(Venda.objects.exists())

    def test_aprovado_cria_a_venda_e_baixa_o_estoque(self):
        pagamento = self.cobrar(cpf="529.982.247-25").data

        resposta = self.simular(pagamento["id"], "aprovado")

        self.assertEqual(resposta.data["status"], "aprovado")
        self.assertEqual(resposta.data["venda"]["total"], "55.80")
        self.assertEqual(resposta.data["venda"]["cpf"], "***.982.247-**")
        self.assertEqual(self.estoque(self.arroz), 8)
        venda = Venda.objects.get()
        self.assertEqual(venda.pagamento, "pix")
        self.assertEqual(venda.cpf, CPF_VALIDO)
        self.assertIsNotNone(venda.turno)

    def test_aprovar_duas_vezes_nao_vende_duas_vezes(self):
        pagamento = Pagamento.objects.get(pk=self.cobrar().data["id"])

        aprovar(pagamento)
        aprovar(pagamento)

        self.assertEqual(Venda.objects.count(), 1)
        self.assertEqual(self.estoque(self.arroz), 8)

    def test_cartao_recusado_nao_mexe_no_estoque(self):
        pagamento = self.cobrar(forma="cartao").data
        self.assertEqual(pagamento["qr_code"], "")

        resposta = self.simular(pagamento["id"], "recusado")

        self.assertEqual(resposta.data["status"], "recusado")
        self.assertIn("Cartão recusado", resposta.data["motivo"])
        self.assertEqual(self.estoque(self.arroz), 10)
        self.assertFalse(Venda.objects.exists())

    def test_recusado_nao_pode_ser_aprovado_depois(self):
        pagamento = self.cobrar().data
        self.simular(pagamento["id"], "recusado")

        resposta = self.simular(pagamento["id"], "aprovado")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Venda.objects.exists())

    def test_qr_vencido_vira_expirado_e_nao_e_aprovado(self):
        pagamento = self.cobrar().data
        Pagamento.objects.filter(pk=pagamento["id"]).update(
            expira_em=timezone.now() - timedelta(seconds=1)
        )

        consulta = self.client.get(reverse("pagamento-detail", args=[pagamento["id"]]))
        resposta = self.simular(pagamento["id"], "aprovado")

        self.assertEqual(consulta.data["status"], "expirado")
        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Venda.objects.exists())

    def test_estoque_que_acabou_no_meio_recusa_o_pagamento(self):
        pagamento = self.cobrar(quantidade=10).data
        Produto.objects.filter(pk=self.arroz.pk).update(estoque=3)

        resposta = self.simular(pagamento["id"], "aprovado")

        self.assertEqual(resposta.data["status"], "recusado")
        self.assertIn("Não deu para fechar a venda", resposta.data["motivo"])
        self.assertFalse(Venda.objects.exists())

    def test_cancelar_pagamento_pendente(self):
        pagamento = self.cobrar().data

        resposta = self.client.post(reverse("pagamento-cancelar", args=[pagamento["id"]]))

        self.assertEqual(resposta.data["status"], "cancelado")

    def test_outro_caixa_nao_ve_o_meu_pagamento(self):
        pagamento = self.cobrar().data
        self.client.force_authenticate(self.carla)

        resposta = self.client.get(reverse("pagamento-detail", args=[pagamento["id"]]))

        self.assertEqual(resposta.status_code, status.HTTP_404_NOT_FOUND)

    def test_dono_ve_todos(self):
        pagamento = self.cobrar().data
        self.client.force_authenticate(self.dono)

        resposta = self.client.get(reverse("pagamento-detail", args=[pagamento["id"]]))

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)

    def test_dinheiro_nao_passa_por_aqui(self):
        resposta = self.cobrar(forma="dinheiro")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cpf_invalido_da_400(self):
        resposta = self.cobrar(cpf="111.111.111-11")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_caixa_sem_turno_nao_cobra(self):
        caixa = Usuario.objects.create_user(email="nova@a.com", password=SENHA)
        self.client.force_authenticate(caixa)

        resposta = self.cobrar()

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_sem_estoque_nem_gera_a_cobranca(self):
        resposta = self.cobrar(quantidade=11)

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Pagamento.objects.exists())

    def test_desconto_com_pin_do_dono(self):
        pagamento = self.cobrar(desconto="5.80", pin_dono="4321").data
        self.assertEqual(pagamento["valor"], "50.00")

        resposta = self.simular(pagamento["id"], "aprovado")

        self.assertEqual(resposta.data["venda"]["total"], "50.00")
        self.assertEqual(Venda.objects.get().desconto_autorizado_por, self.dono)

    def test_desconto_com_pin_errado_da_403(self):
        resposta = self.cobrar(desconto="5.80", pin_dono="0000")

        self.assertEqual(resposta.status_code, status.HTTP_403_FORBIDDEN)

    def test_desconto_acima_de_30_por_cento_da_400(self):
        resposta = self.cobrar(desconto="20.00", pin_dono="4321")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_totem_nao_cobra_item_restrito_sem_liberacao(self):
        self.client.force_authenticate(self.totem)

        resposta = self.cobrar(codigo="7890000000007", quantidade=1)

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_totem_nao_da_desconto(self):
        self.client.force_authenticate(self.totem)

        resposta = self.cobrar(desconto="1.00", pin_dono="4321")

        self.assertEqual(resposta.status_code, status.HTTP_403_FORBIDDEN)

    def test_totem_paga_pix_sem_turno(self):
        self.client.force_authenticate(self.totem)
        pagamento = self.cobrar(quantidade=1).data

        resposta = self.simular(pagamento["id"], "aprovado")

        self.assertEqual(resposta.data["status"], "aprovado")
        self.assertIsNone(Venda.objects.get().turno)

    @override_settings(PAGAMENTO_PROVEDOR="simulado")
    def test_simular_so_existe_no_provedor_simulado(self):
        pagamento = self.cobrar().data
        Pagamento.objects.filter(pk=pagamento["id"]).update(provedor="mercadopago")

        resposta = self.simular(pagamento["id"], "aprovado")

        self.assertEqual(resposta.status_code, status.HTTP_404_NOT_FOUND)
