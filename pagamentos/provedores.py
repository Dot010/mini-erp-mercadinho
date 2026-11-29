"""Os provedores de pagamento: padrão Strategy.

Cada provedor sabe criar uma cobrança do seu jeito. O resto do sistema só conversa
com a "interface": criar_cobranca() e consultar(). Trocar é só mudar a variável
PAGAMENTO_PROVEDOR ("simulado" ou "mercadopago").
"""

import hashlib
import hmac
import logging
import uuid

import httpx
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError

log = logging.getLogger(__name__)


def _campo(id_campo, valor):
    return f"{id_campo}{len(valor):02d}{valor}"


def crc16(texto):
    """CRC16-CCITT, o "dígito verificador" no fim de todo Pix copia e cola."""
    crc = 0xFFFF
    for byte in texto.encode():
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return f"{crc:04X}"


def pix_copia_e_cola(valor, txid, chave, nome, cidade):
    """Monta o texto do QR Code no padrão do Banco Central (BR Code / EMV)."""
    conta = _campo("00", "br.gov.bcb.pix") + _campo("01", chave)
    corpo = (
        _campo("00", "01")
        + _campo("26", conta)
        + _campo("52", "0000")
        + _campo("53", "986")  # real
        + _campo("54", f"{valor:.2f}")
        + _campo("58", "BR")
        + _campo("59", nome[:25])
        + _campo("60", cidade[:15])
        + _campo("62", _campo("05", txid[:25]))
        + "6304"
    )
    return corpo + crc16(corpo)


class ProvedorSimulado:
    """Finge ser o banco. A aprovação vem dos botões "simular" da demo."""

    nome = "simulado"
    # Uma chave que não existe (.invalid é reservado): ninguém paga de verdade sem querer.
    CHAVE = "demo@balcao.invalid"

    def criar_cobranca(self, pagamento):
        id_externo = uuid.uuid4().hex
        qr = ""
        if pagamento.forma == "pix":
            qr = pix_copia_e_cola(
                pagamento.valor, id_externo, self.CHAVE, "MERCADO BOA VISTA", "SAO PAULO"
            )
        return {"id_externo": id_externo, "qr_code": qr}

    def consultar(self, pagamento):
        return None  # quem "responde" no simulado são os botões da demo


class ProvedorMercadoPago:
    """Pix de verdade pela API do Mercado Pago (use as credenciais de TESTE no sandbox).

    O cartão continua no simulado: a maquininha (Point) só funciona com o aparelho físico.
    """

    nome = "mercadopago"
    URL = "https://api.mercadopago.com/v1/payments"
    # Como o Mercado Pago chama cada situação -> como o Balcão chama.
    STATUS = {
        "approved": "aprovado",
        "rejected": "recusado",
        "cancelled": "cancelado",
        "refunded": "cancelado",
        "charged_back": "cancelado",
    }

    def __init__(self):
        self.token = settings.MERCADOPAGO_ACCESS_TOKEN
        if not self.token:
            raise ImproperlyConfigured("Falta o MERCADOPAGO_ACCESS_TOKEN.")

    def _pedir(self, metodo, url, **opcoes):
        cabecalhos = {"Authorization": f"Bearer {self.token}", **opcoes.pop("headers", {})}
        try:
            resposta = httpx.request(metodo, url, headers=cabecalhos, timeout=10, **opcoes)
            resposta.raise_for_status()
        except httpx.HTTPError as erro:
            # O token nunca vai para o log nem para a tela.
            log.warning("Mercado Pago falhou: %s", type(erro).__name__)
            raise ValidationError(
                "O Pix não respondeu agora. Tente de novo ou use outra forma de pagamento."
            ) from erro
        return resposta.json()

    def criar_cobranca(self, pagamento):
        corpo = {
            "transaction_amount": float(pagamento.valor),
            "description": f"Balcão · cobrança #{pagamento.pk}",
            "payment_method_id": "pix",
            "external_reference": str(pagamento.pk),
            "date_of_expiration": pagamento.expira_em.isoformat(timespec="milliseconds"),
            "payer": {"email": settings.MERCADOPAGO_EMAIL_PAGADOR},
        }
        if settings.MERCADOPAGO_URL_AVISO:
            corpo["notification_url"] = settings.MERCADOPAGO_URL_AVISO
        # A chave de idempotência: se a internet piscar e o pedido for repetido,
        # o Mercado Pago devolve a mesma cobrança em vez de criar outra.
        dados = self._pedir(
            "POST", self.URL, json=corpo, headers={"X-Idempotency-Key": f"balcao-{pagamento.pk}"}
        )
        return {
            "id_externo": str(dados["id"]),
            "qr_code": dados["point_of_interaction"]["transaction_data"]["qr_code"],
        }

    def consultar(self, pagamento):
        """Pergunta ao Mercado Pago como está a cobrança. None = ainda pendente."""
        dados = self._pedir("GET", f"{self.URL}/{pagamento.id_externo}")
        return self.STATUS.get(dados.get("status"))


def assinatura_valida(x_signature, x_request_id, data_id, segredo):
    """Confere se o aviso (webhook) veio mesmo do Mercado Pago.

    O cabeçalho x-signature traz "ts=...,v1=...". O v1 é um HMAC-SHA256 de um texto
    montado com o id do pagamento, o x-request-id e o ts, usando o segredo que só nós
    e o Mercado Pago sabemos. Sem o segredo, ninguém consegue forjar um "pagou!".
    """
    if not segredo or not x_signature:
        return False
    partes = dict(
        parte.strip().split("=", 1) for parte in x_signature.split(",") if "=" in parte
    )
    ts, recebida = partes.get("ts"), partes.get("v1")
    if not ts or not recebida:
        return False
    manifesto = f"id:{data_id.lower()};request-id:{x_request_id};ts:{ts};"
    esperada = hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada, recebida)


def provedor(forma="pix"):
    if settings.PAGAMENTO_PROVEDOR == ProvedorMercadoPago.nome and forma == "pix":
        return ProvedorMercadoPago()
    return ProvedorSimulado()


def provedor_de(pagamento):
    """O provedor que criou esta cobrança (pode ser outro que o de hoje)."""
    if pagamento.provedor == ProvedorMercadoPago.nome:
        return ProvedorMercadoPago()
    return ProvedorSimulado()
