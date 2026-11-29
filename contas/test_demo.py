import os
from decimal import Decimal
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from contas.demo import PRODUTOS, SENHA_DEMO, criar_historico, popular
from contas.models import Usuario
from estoque.models import Produto
from fiado.models import Cliente
from fiado.services import saldo
from pagamentos.models import Pagamento
from pagamentos.services import aprovar, iniciar_pagamento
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
        baguncada = registrar_venda(bia, [(cafe, 2)], "pix")
        Produto.objects.create(nome="Bagunça", codigo_barras="123", preco=Decimal("1.00"))
        bia.set_password("outra-senha")
        bia.save()

        with mock.patch.dict(os.environ, {"CRON_SECRET": SEGREDO}):
            resposta = self.chamar(f"Bearer {SEGREDO}")

        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Venda.objects.filter(pk=baguncada.pk).exists())
        self.assertFalse(Venda.objects.filter(criada_em__date=timezone.localdate()).exists())
        self.assertFalse(Produto.objects.filter(nome="Bagunça").exists())
        self.assertEqual(Produto.objects.count(), len(PRODUTOS))
        self.assertEqual(Produto.objects.get(codigo_barras="7890000000004").estoque, 24)
        bia.refresh_from_db()
        self.assertTrue(bia.check_password(SENHA_DEMO))

    def test_reset_tira_quem_os_visitantes_cadastraram(self):
        Usuario.objects.create_user(email="visitante@a.com", password="x")

        with mock.patch.dict(os.environ, {"CRON_SECRET": SEGREDO}):
            self.chamar(f"Bearer {SEGREDO}")

        self.assertFalse(Usuario.objects.filter(email="visitante@a.com").exists())
        self.assertEqual(Usuario.objects.count(), 4)

    def test_reset_apaga_os_pix_da_demo_tambem(self):
        # O Pagamento aponta para a Venda (PROTECT): se não sair antes, o reset quebra.
        bia = Usuario.objects.get(email="bia@mercadinho.com")
        cafe = Produto.objects.get(codigo_barras="7890000000004")
        aprovar(iniciar_pagamento(bia, "pix", [(cafe, 1)]))

        with mock.patch.dict(os.environ, {"CRON_SECRET": SEGREDO}):
            resposta = self.chamar(f"Bearer {SEGREDO}")

        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Pagamento.objects.exists())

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


class HistoricoTest(TestCase):
    def setUp(self):
        popular(SENHA_DEMO)
        criar_historico(dias=30)

    def test_tem_vendas_nos_ultimos_30_dias_e_nenhuma_hoje(self):
        datas = Venda.objects.values_list("criada_em", flat=True)
        dias = {timezone.localtime(data).date() for data in datas}

        self.assertGreaterEqual(len(dias), 28)
        self.assertNotIn(timezone.localdate(), dias)

    def test_o_estoque_final_continua_o_da_lista(self):
        for _, codigo, _, quantidade, _ in PRODUTOS:
            estoque = Produto.objects.get(codigo_barras=codigo).estoque
            self.assertEqual(estoque, Decimal(quantidade))

    def test_a_caderneta_da_demo_tem_quem_deve(self):
        self.assertEqual(saldo(Cliente.objects.get(nome="Dona Cida")), Decimal("25.97"))
        self.assertEqual(saldo(Cliente.objects.get(nome="Seu Zé")), Decimal("63.29"))
        self.assertEqual(saldo(Cliente.objects.get(nome="Marcos da oficina")), Decimal("0.00"))

    def test_sai_sempre_igual(self):
        primeira = list(Venda.objects.order_by("criada_em").values_list("total", flat=True))
        Venda.objects.all().delete()
        criar_historico(dias=30)
        segunda = list(Venda.objects.order_by("criada_em").values_list("total", flat=True))

        self.assertEqual(primeira, segunda)
