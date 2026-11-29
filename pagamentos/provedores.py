"""Os provedores de pagamento: padrão Strategy.

Cada provedor sabe criar uma cobrança do seu jeito. O resto do sistema só conversa
com a "interface" (criar_cobranca). Hoje existe o simulado; no pacote 7 entra o
Mercado Pago, e trocar é só mudar a variável PAGAMENTO_PROVEDOR.
"""

import uuid

from django.conf import settings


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


PROVEDORES = {ProvedorSimulado.nome: ProvedorSimulado}


def provedor():
    return PROVEDORES[settings.PAGAMENTO_PROVEDOR]()
