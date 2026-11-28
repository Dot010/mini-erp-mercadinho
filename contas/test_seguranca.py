from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from contas.models import Usuario
from contas.seguranca import LoginRecusado, entrar

SENHA = "Senha-forte-123"


class BloqueioTest(TestCase):
    def setUp(self):
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        self.pedido = RequestFactory().post("/api/login/")

    def errar(self, vezes):
        for _ in range(vezes):
            with self.assertRaises(LoginRecusado):
                entrar(self.pedido, "bia@a.com", "errada")

    def test_cinco_erros_bloqueiam_mesmo_com_a_senha_certa(self):
        self.errar(5)

        with self.assertRaises(LoginRecusado) as recusa:
            entrar(self.pedido, "bia@a.com", SENHA)

        self.assertEqual(recusa.exception.status, 423)
        self.assertIn("bloqueada", recusa.exception.mensagem)

    def test_quatro_erros_ainda_deixam_entrar_e_zeram_a_conta(self):
        self.errar(4)

        entrar(self.pedido, "bia@a.com", SENHA)

        self.bia.refresh_from_db()
        self.assertEqual(self.bia.tentativas_erradas, 0)

    def test_depois_do_tempo_o_bloqueio_acaba(self):
        self.bia.bloqueado_ate = timezone.now() - timedelta(minutes=1)
        self.bia.save()

        usuario = entrar(self.pedido, "bia@a.com", SENHA)

        self.assertEqual(usuario, self.bia)
        self.bia.refresh_from_db()
        self.assertIsNone(self.bia.bloqueado_ate)

    @override_settings(BLOQUEIO_DEPOIS_DE=0)
    def test_bloqueio_pode_ser_desligado(self):
        self.errar(10)

        self.assertEqual(entrar(self.pedido, "bia@a.com", SENHA), self.bia)


@override_settings(TURNSTILE_SECRET="segredo-de-teste")
class CaptchaTest(TestCase):
    def setUp(self):
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        self.pedido = RequestFactory().post("/api/login/")

    def test_depois_de_3_erros_pede_o_captcha(self):
        for _ in range(3):
            with self.assertRaises(LoginRecusado):
                entrar(self.pedido, "bia@a.com", "errada")

        with self.assertRaises(LoginRecusado) as recusa:
            entrar(self.pedido, "bia@a.com", SENHA)

        self.assertEqual(recusa.exception.status, 400)
        self.assertTrue(recusa.exception.captcha)

    def test_com_o_captcha_resolvido_entra(self):
        self.bia.tentativas_erradas = 3
        self.bia.save()

        with mock.patch("contas.seguranca.captcha_valido", return_value=True):
            usuario = entrar(self.pedido, "bia@a.com", SENHA, captcha="ok")

        self.assertEqual(usuario, self.bia)

    @override_settings(TURNSTILE_SECRET="")
    def test_sem_turnstile_configurado_nunca_pede(self):
        self.bia.tentativas_erradas = 4
        self.bia.save()

        self.assertEqual(entrar(self.pedido, "bia@a.com", SENHA), self.bia)


class TokenQueExpiraTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)

    def envelhecer(self, token, horas):
        Token.objects.filter(pk=token.pk).update(created=timezone.now() - timedelta(hours=horas))

    def test_token_de_mais_de_8_horas_nao_vale_mais(self):
        token = Token.objects.create(user=self.bia)
        self.envelhecer(token, 9)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        resposta = self.client.get(reverse("eu"))

        self.assertEqual(resposta.status_code, 401)
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())

    def test_token_novo_vale(self):
        token = Token.objects.create(user=self.bia)
        self.envelhecer(token, 7)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        self.assertEqual(self.client.get(reverse("eu")).status_code, 200)

    def test_login_troca_o_token_vencido_por_um_novo(self):
        velho = Token.objects.create(user=self.bia)
        self.envelhecer(velho, 9)

        resposta = self.client.post(
            reverse("login"), {"email": "bia@a.com", "password": SENHA}, format="json"
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertNotEqual(resposta.data["token"], velho.key)

    def test_conta_bloqueada_responde_423_com_mensagem(self):
        self.bia.bloqueado_ate = timezone.now() + timedelta(minutes=10)
        self.bia.save()

        resposta = self.client.post(
            reverse("login"), {"email": "bia@a.com", "password": SENHA}, format="json"
        )

        self.assertEqual(resposta.status_code, 423)
        self.assertIn("10 min", resposta.data["detail"])
