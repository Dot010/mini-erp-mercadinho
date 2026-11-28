import os
from decimal import Decimal
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse

from contas.demo import PRODUTOS, SENHA_DEMO, popular
from contas.models import Usuario
from estoque.models import Produto
from vendas.models import Venda
from vendas.services import registrar_venda

SEGREDO = "segredo-so-do-teste"


class ResetarDemoTest(TestCase):
    def setUp(self):
        popular(SENHA_DEMO)
        self.url = reverse("resetar-demo")

    def chamar(self, cabecalho=None):
        extra = {"HTTP_AUTHORIZATION": cabecalho} if cabecalho else {}
        return self.client.get(self.url, **extra)

    def test_sem_segredo_configurado_a_rota_nao_existe(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CRON_SECRET", None)
            resposta = self.chamar(f"Bearer {SEGREDO}")

        self.assertEqual(resposta.status_code, 404)

    def test_segredo_errado_da_401_e_nao_apaga_nada(self):
        Produto.objects.create(nome="Bagunça", codigo_barras="123", preco=Decimal("1.00"))

        with mock.patch.dict(os.environ, {"CRON_SECRET": SEGREDO}):
            resposta = self.chamar("Bearer chute")

        self.assertEqual(resposta.status_code, 401)
        self.assertTrue(Produto.objects.filter(nome="Bagunça").exists())

    def test_segredo_certo_volta_a_demo_ao_comeco(self):
        bia = Usuario.objects.get(email="bia@mercadinho.com")
        cafe = Produto.objects.get(codigo_barras="7890000000004")
        registrar_venda(bia, [(cafe, 2)], "pix")
        Produto.objects.create(nome="Bagunça", codigo_barras="123", preco=Decimal("1.00"))
        bia.set_password("outra-senha")
        bia.save()

        with mock.patch.dict(os.environ, {"CRON_SECRET": SEGREDO}):
            resposta = self.chamar(f"Bearer {SEGREDO}")

        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Venda.objects.exists())
        self.assertFalse(Produto.objects.filter(nome="Bagunça").exists())
        self.assertEqual(Produto.objects.count(), len(PRODUTOS))
        self.assertEqual(Produto.objects.get(codigo_barras="7890000000004").estoque, 24)
        bia.refresh_from_db()
        self.assertTrue(bia.check_password(SENHA_DEMO))

    def test_post_nao_e_aceito(self):
        with mock.patch.dict(os.environ, {"CRON_SECRET": SEGREDO}):
            resposta = self.client.post(self.url, HTTP_AUTHORIZATION=f"Bearer {SEGREDO}")

        self.assertEqual(resposta.status_code, 405)


class PopularDemoTest(TestCase):
    def test_em_producao_nao_roda_sem_permissao(self):
        with mock.patch.dict(os.environ, {"PERMITIR_DEMO": ""}):
            with self.assertRaises(CommandError):
                call_command("popular_demo", "--senha", SENHA_DEMO, stdout=StringIO())

    def test_cria_a_equipe_e_os_produtos(self):
        with mock.patch.dict(os.environ, {"PERMITIR_DEMO": "True"}):
            call_command("popular_demo", "--senha", SENHA_DEMO, stdout=StringIO())

        self.assertEqual(Usuario.objects.count(), 4)
        self.assertEqual(Produto.objects.count(), len(PRODUTOS))
        dono = Usuario.objects.get(email="dono@mercadinho.com")
        self.assertFalse(dono.is_superuser)  # na demo, o dono não é admin
