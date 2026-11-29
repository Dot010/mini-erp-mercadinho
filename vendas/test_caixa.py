from decimal import Decimal

from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from contas.models import Usuario
from estoque.models import Movimentacao, Produto
from estoque.services import registrar_movimentacao
from vendas.models import Venda

SENHA = "Senha-forte-123"


class CaixaTest(APITestCase):
    """Turno, troco, desconto com PIN do dono e sangria."""

    def setUp(self):
        cache.clear()  # zera o limite de tentativas de PIN entre um teste e outro
        self.dono = Usuario.objects.create_user(
            email="dono@a.com", password=SENHA, papel=Usuario.Papel.DONO
        )
        self.dono.definir_pin("4321")
        self.dono.save()
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        self.arroz = Produto.objects.create(
            nome="Arroz 5kg", codigo_barras="7890000000001", preco=Decimal("27.90")
        )
        registrar_movimentacao(self.arroz, Movimentacao.Tipo.ENTRADA, 20, self.dono)
        self.client.force_authenticate(self.bia)

    def vender(self, **extra):
        corpo = {"pagamento": "dinheiro", "itens": [{"produto": "7890000000001", "quantidade": 1}]}
        return self.client.post(reverse("venda-list"), {**corpo, **extra}, format="json")

    def abrir(self, fundo="100.00"):
        return self.client.post(reverse("turno"), {"fundo": fundo}, format="json")

    # --- turno ---

    def test_caixa_sem_turno_nao_vende(self):
        resposta = self.vender()

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Abra o caixa", resposta.data["detail"])

    def test_dono_vende_sem_turno(self):
        self.client.force_authenticate(self.dono)

        self.assertEqual(self.vender().status_code, status.HTTP_201_CREATED)

    def test_nao_abre_dois_turnos(self):
        self.abrir()

        resposta = self.abrir()

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_fechar_confere_o_dinheiro_da_gaveta(self):
        self.abrir("100.00")
        self.vender()  # +27,90 em dinheiro
        self.vender(pagamento="pix")  # pix não entra na gaveta
        self.client.post(reverse("sangria"), {"valor": "50.00", "motivo": "cofre"}, format="json")

        resposta = self.client.post(reverse("fechar-turno"), {"contado": "77.00"}, format="json")

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertEqual(resposta.data["esperado"], "77.90")  # 100 + 27,90 - 50
        self.assertEqual(resposta.data["diferenca"], "-0.90")  # faltaram 90 centavos
        self.assertIsNone(self.client.get(reverse("turno")).data)

    def test_na_gaveta_sempre_com_2_casas(self):
        self.abrir("100.00")
        self.vender()

        self.assertEqual(self.client.get(reverse("turno")).data["na_gaveta"], "127.90")

    def test_sangria_maior_que_a_gaveta_da_400(self):
        self.abrir("100.00")

        resposta = self.client.post(reverse("sangria"), {"valor": "150.00"}, format="json")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    # --- troco ---

    def test_troco_no_dinheiro(self):
        self.abrir()

        resposta = self.vender(recebido="50.00")

        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resposta.data["troco"], "22.10")

    def test_recebido_menor_que_o_total_da_400_e_nada_fica_gravado(self):
        self.abrir()

        resposta = self.vender(recebido="20.00")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Venda.objects.exists())
        self.arroz.refresh_from_db()
        self.assertEqual(self.arroz.estoque, 20)

    # --- desconto ---

    def test_desconto_sem_o_pin_do_dono_da_403(self):
        self.abrir()

        resposta = self.vender(desconto="2.00", pin_dono="0000")

        self.assertEqual(resposta.status_code, status.HTTP_403_FORBIDDEN)

    def test_desconto_com_o_pin_do_dono(self):
        self.abrir()

        resposta = self.vender(desconto="2.90", pin_dono="4321")

        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resposta.data["total"], "25.00")
        self.assertEqual(Venda.objects.get().desconto_autorizado_por, self.dono)

    def test_desconto_acima_de_30_por_cento_da_400(self):
        self.abrir()

        resposta = self.vender(desconto="10.00", pin_dono="4321")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_desconto_sai_do_lucro(self):
        Produto.objects.filter(pk=self.arroz.pk).update(custo=Decimal("20.00"))
        self.abrir()
        self.vender(desconto="2.90", pin_dono="4321")  # (27,90 - 20,00) - 2,90 = 5,00
        self.client.force_authenticate(self.dono)

        self.assertEqual(self.client.get(reverse("painel")).data["lucro"], "5.00")


class PinTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.dono = Usuario.objects.create_user(
            email="dono@a.com", password=SENHA, papel=Usuario.Papel.DONO
        )
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        self.client.force_authenticate(self.bia)

    def test_definir_o_pin_pede_a_senha(self):
        errada = self.client.post(
            reverse("meu-pin"), {"senha": "chute", "pin": "1111"}, format="json"
        )
        certa = self.client.post(reverse("meu-pin"), {"senha": SENHA, "pin": "1111"}, format="json")

        self.assertEqual(errada.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(certa.status_code, status.HTTP_204_NO_CONTENT)
        self.bia.refresh_from_db()
        self.assertTrue(self.bia.confere_pin("1111"))
        self.assertNotEqual(self.bia.pin, "1111")  # guardado com hash

    def test_pin_com_letra_nao_vale(self):
        resposta = self.client.post(
            reverse("meu-pin"), {"senha": SENHA, "pin": "12a4"}, format="json"
        )

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_conferir_o_meu_pin_e_o_do_dono(self):
        self.bia.definir_pin("1111")
        self.bia.save()
        self.dono.definir_pin("9999")
        self.dono.save()
        conferir = reverse("conferir-pin")

        self.assertEqual(self.client.post(conferir, {"pin": "1111"}).status_code, 204)
        self.assertEqual(self.client.post(conferir, {"pin": "9999"}).status_code, 403)
        self.assertEqual(self.client.post(conferir, {"pin": "9999", "de": "dono"}).status_code, 204)

    def test_depois_de_5_tentativas_o_pin_trava(self):
        conferir = reverse("conferir-pin")
        for _ in range(5):
            self.client.post(conferir, {"pin": "0000"})

        resposta = self.client.post(conferir, {"pin": "0000"})

        self.assertEqual(resposta.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
