from unittest import mock

from django.db import OperationalError
from django.test import TestCase
from django.urls import reverse


class SaudeTest(TestCase):
    def test_tudo_ok(self):
        resposta = self.client.get(reverse("saude"))

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), {"status": "ok", "banco": "ok"})

    def test_banco_fora_do_ar_da_503(self):
        with mock.patch(
            "config.saude.connection.ensure_connection", side_effect=OperationalError
        ):
            resposta = self.client.get(reverse("saude"))

        self.assertEqual(resposta.status_code, 503)


class DocumentacaoTest(TestCase):
    def test_schema_da_api_e_gerado(self):
        resposta = self.client.get(reverse("schema"))

        self.assertEqual(resposta.status_code, 200)
        self.assertIn(b"/api/vendas/", resposta.content)

    def test_pagina_da_documentacao_abre(self):
        resposta = self.client.get(reverse("docs"))

        self.assertEqual(resposta.status_code, 200)
