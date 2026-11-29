import hashlib
import hmac
from decimal import Decimal
from unittest import mock

import httpx
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from contas.models import Usuario
from estoque.models import Movimentacao, Produto
from estoque.services import registrar_movimentacao
from vendas.models import Venda
from vendas.services import abrir_turno

from .models import Pagamento
from .provedores import ProvedorMercadoPago, assinatura_valida
from .services import iniciar_pagamento

SENHA = "Senha-forte-123"
SEGREDO = "segredo-do-webhook"
MP = {
    "PAGAMENTO_PROVEDOR": "mercadopago",
    "MERCADOPAGO_ACCESS_TOKEN": "TEST-token-de-mentira",
    "MERCADOPAGO_WEBHOOK_SECRET": SEGREDO,
    "MERCADOPAGO_URL_AVISO": "https://balcao.exemplo/api/pagamentos/webhook/mercadopago/",
}


def resposta(status_http, corpo):
    return httpx.Response(status_http, json=corpo, request=httpx.Request("GET", "https://x"))


def criado(id_mp=1234):
    return resposta(
        201,
        {
            "id": id_mp,
            "status": "pending",
            "point_of_interaction": {"transaction_data": {"qr_code": "00020126...6304ABCD"}},
        },
    )


def assinar(data_id, request_id="req-1", ts="1700000000"):
    manifesto = f"id:{data_id};request-id:{request_id};ts:{ts};"
    v1 = hmac.new(SEGREDO.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    return {"HTTP_X_SIGNATURE": f"ts={ts},v1={v1}", "HTTP_X_REQUEST_ID": request_id}


@override_settings(**MP)
class MercadoPagoTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.dono = Usuario.objects.create_user(
            email="dono@a.com", password=SENHA, papel=Usuario.Papel.DONO
        )
        self.bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        abrir_turno(self.bia, Decimal("100.00"))
        self.arroz = Produto.objects.create(
            nome="Arroz", codigo_barras="7890000000001", preco=Decimal("27.90")
        )
        registrar_movimentacao(self.arroz, Movimentacao.Tipo.ENTRADA, 10, self.dono)
        self.arroz.refresh_from_db()
        self.webhook = reverse("webhook-mercadopago")

    def cobrar(self):
        with mock.patch("httpx.request", return_value=criado()) as pedido:
            pagamento = iniciar_pagamento(self.bia, "pix", [(self.arroz, 2)])
        return pagamento, pedido

    def avisar(self, data_id="1234", status_mp="approved", **cabecalhos):
        with mock.patch("httpx.request", return_value=resposta(200, {"status": status_mp})):
            return self.client.post(
                f"{self.webhook}?data.id={data_id}&type=payment",
                {"action": "payment.updated", "data": {"id": data_id}},
                format="json",
                **(cabecalhos or assinar(data_id)),
            )

    def test_cria_o_pix_no_mercado_pago(self):
        pagamento, pedido = self.cobrar()

        self.assertEqual(pagamento.provedor, "mercadopago")
        self.assertEqual(pagamento.id_externo, "1234")
        self.assertEqual(pagamento.qr_code, "00020126...6304ABCD")
        metodo, url = pedido.call_args.args
        opcoes = pedido.call_args.kwargs
        self.assertEqual((metodo, url), ("POST", ProvedorMercadoPago.URL))
        self.assertEqual(opcoes["json"]["transaction_amount"], 55.8)
        self.assertEqual(opcoes["json"]["external_reference"], str(pagamento.pk))
        self.assertEqual(opcoes["json"]["notification_url"], MP["MERCADOPAGO_URL_AVISO"])
        self.assertEqual(opcoes["headers"]["X-Idempotency-Key"], f"balcao-{pagamento.pk}")
        self.assertEqual(opcoes["headers"]["Authorization"], "Bearer TEST-token-de-mentira")

    def test_cartao_continua_no_simulado(self):
        with mock.patch("httpx.request") as pedido:
            pagamento = iniciar_pagamento(self.bia, "cartao", [(self.arroz, 1)])

        self.assertEqual(pagamento.provedor, "simulado")
        pedido.assert_not_called()

    def test_banco_fora_do_ar_nao_cria_cobranca(self):
        with mock.patch("httpx.request", side_effect=httpx.ConnectError("caiu")):
            with self.assertRaisesMessage(ValidationError, "não respondeu"):
                iniciar_pagamento(self.bia, "pix", [(self.arroz, 1)])

        self.assertFalse(Pagamento.objects.exists())  # o atomic desfez tudo

    def test_aviso_assinado_aprova_e_cria_a_venda(self):
        pagamento, _ = self.cobrar()

        resposta_http = self.avisar()

        self.assertEqual(resposta_http.status_code, status.HTTP_200_OK)
        pagamento.refresh_from_db()
        self.assertEqual(pagamento.status, "aprovado")
        self.assertEqual(Venda.objects.get().total, Decimal("55.80"))

    def test_aviso_repetido_nao_vende_duas_vezes(self):
        self.cobrar()

        self.avisar()
        self.avisar()

        self.assertEqual(Venda.objects.count(), 1)

    def test_aviso_sem_assinatura_certa_da_401(self):
        self.cobrar()
        falsa = {"HTTP_X_SIGNATURE": "ts=1,v1=chute", "HTTP_X_REQUEST_ID": "req-1"}

        resposta_http = self.avisar(**falsa)

        self.assertEqual(resposta_http.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(Venda.objects.exists())

    def test_nao_acredita_no_corpo_do_aviso(self):
        # O aviso diz "pagou", mas a API do banco diz que ainda está pendente.
        pagamento, _ = self.cobrar()

        self.avisar(status_mp="pending")

        pagamento.refresh_from_db()
        self.assertEqual(pagamento.status, "pendente")
        self.assertFalse(Venda.objects.exists())

    def test_pix_recusado_pelo_banco(self):
        pagamento, _ = self.cobrar()

        self.avisar(status_mp="rejected")

        pagamento.refresh_from_db()
        self.assertEqual(pagamento.status, "recusado")

    def test_aviso_de_pagamento_desconhecido_responde_200(self):
        resposta_http = self.avisar(data_id="999")

        self.assertEqual(resposta_http.status_code, status.HTTP_200_OK)

    def test_a_tela_pergunta_ao_banco_quando_o_aviso_atrasa(self):
        pagamento, _ = self.cobrar()
        self.client.force_authenticate(self.bia)

        with mock.patch("httpx.request", return_value=resposta(200, {"status": "approved"})):
            dados = self.client.get(reverse("pagamento-detail", args=[pagamento.pk])).data

        self.assertEqual(dados["status"], "aprovado")
        self.assertFalse(dados["simulado"])

    def test_nao_pergunta_ao_banco_a_cada_2_segundos(self):
        pagamento, _ = self.cobrar()
        self.client.force_authenticate(self.bia)
        url = reverse("pagamento-detail", args=[pagamento.pk])

        with mock.patch("httpx.request", return_value=resposta(200, {"status": "pending"})) as p:
            self.client.get(url)
            self.client.get(url)

        self.assertEqual(p.call_count, 1)  # a segunda olhada ficou no cache de 5 s

    def test_sem_os_botoes_de_simular(self):
        pagamento, _ = self.cobrar()
        self.client.force_authenticate(self.bia)

        resposta_http = self.client.post(
            reverse("pagamento-simular", args=[pagamento.pk]), {"resultado": "aprovado"}
        )

        self.assertEqual(resposta_http.status_code, status.HTTP_404_NOT_FOUND)


class AssinaturaTest(APITestCase):
    def test_confere_o_hmac(self):
        cabecalhos = assinar("abc")

        self.assertTrue(
            assinatura_valida(cabecalhos["HTTP_X_SIGNATURE"], "req-1", "ABC", SEGREDO)
        )
        self.assertFalse(assinatura_valida(cabecalhos["HTTP_X_SIGNATURE"], "req-2", "abc", SEGREDO))
        self.assertFalse(assinatura_valida("", "req-1", "abc", SEGREDO))
        self.assertFalse(assinatura_valida("ts=1", "req-1", "abc", SEGREDO))
        self.assertFalse(assinatura_valida(cabecalhos["HTTP_X_SIGNATURE"], "req-1", "abc", ""))

    @override_settings(PAGAMENTO_PROVEDOR="mercadopago", MERCADOPAGO_ACCESS_TOKEN="")
    def test_sem_token_avisa_na_hora(self):
        with self.assertRaises(ImproperlyConfigured):
            ProvedorMercadoPago()

    def test_webhook_nao_existe_com_o_simulado(self):
        resposta_http = self.client.post(reverse("webhook-mercadopago"), {}, format="json")

        self.assertEqual(resposta_http.status_code, status.HTTP_404_NOT_FOUND)
