from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from contas.models import Usuario

SENHA = "Senha-forte-123"


class EquipeTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.dono = Usuario.objects.create_user(
            email="dono@a.com", password=SENHA, first_name="Ana", papel=Usuario.Papel.DONO
        )
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA, first_name="Bia")
        self.client.force_authenticate(self.dono)

    def test_dono_cadastra_um_caixa(self):
        resposta = self.client.post(
            reverse("equipe-list"),
            {
                "email": "rui@a.com",
                "first_name": "Rui",
                "papel": "caixa",
                "senha": "Provisoria-2026",
            },
            format="json",
        )

        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("senha", resposta.data)
        self.assertTrue(Usuario.objects.get(email="rui@a.com").check_password("Provisoria-2026"))

    def test_senha_fraca_nao_passa(self):
        resposta = self.client.post(
            reverse("equipe-list"),
            {"email": "rui@a.com", "first_name": "Rui", "papel": "caixa", "senha": "123"},
            format="json",
        )

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_dono_desativa_a_bia(self):
        resposta = self.client.patch(
            reverse("equipe-detail", args=[self.bia.pk]), {"is_active": False}, format="json"
        )

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.bia.refresh_from_db()
        self.assertFalse(self.bia.is_active)

    def test_dono_nao_se_desativa(self):
        resposta = self.client.patch(
            reverse("equipe-detail", args=[self.dono.pk]), {"is_active": False}, format="json"
        )

        self.assertEqual(resposta.status_code, status.HTTP_403_FORBIDDEN)

    def test_caixa_nao_ve_a_equipe(self):
        self.client.force_authenticate(self.bia)

        self.assertEqual(self.client.get(reverse("equipe-list")).status_code, 403)

    @override_settings(PROTEGER_DEMO=True)
    def test_na_demo_as_contas_de_exemplo_ficam_travadas(self):
        bia_demo = Usuario.objects.create_user(email="bia@mercadinho.com", password=SENHA)

        resposta = self.client.patch(
            reverse("equipe-detail", args=[bia_demo.pk]), {"is_active": False}, format="json"
        )

        self.assertEqual(resposta.status_code, status.HTTP_403_FORBIDDEN)


class TrocarSenhaTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        self.token = Token.objects.create(user=self.bia)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

    def trocar(self, atual, nova):
        return self.client.post(
            reverse("trocar-senha"), {"atual": atual, "nova": nova}, format="json"
        )

    def test_troca_e_derruba_as_outras_sessoes(self):
        resposta = self.trocar(SENHA, "Outra-senha-forte-9")

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertNotEqual(resposta.data["token"], self.token.key)
        self.assertFalse(Token.objects.filter(key=self.token.key).exists())
        self.bia.refresh_from_db()
        self.assertTrue(self.bia.check_password("Outra-senha-forte-9"))

    def test_senha_atual_errada(self):
        self.assertEqual(self.trocar("chute", "Outra-senha-forte-9").status_code, 403)

    def test_nova_senha_fraca(self):
        self.assertEqual(self.trocar(SENHA, "12345678").status_code, 400)
