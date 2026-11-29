from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Cliente(models.Model):
    """Quem compra fiado: a caderneta do mercadinho de bairro."""

    nome = models.CharField(max_length=100)
    telefone = models.CharField(max_length=20, blank=True)
    # Até quanto ele pode dever. Quem decide é o dono.
    limite = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Recebimento(models.Model):
    """O cliente pagou o fiado (tudo ou uma parte).

    O saldo não fica guardado em lugar nenhum: é sempre compras fiado - recebimentos.
    Assim ele nunca "desencontra" (é o mesmo jeito do estoque com as movimentações).
    """

    class Forma(models.TextChoices):
        DINHEIRO = "dinheiro", "Dinheiro"
        PIX = "pix", "Pix"
        CARTAO = "cartao", "Cartão"

    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="recebimentos")
    valor = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    forma = models.CharField(max_length=8, choices=Forma.choices)
    recebido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recebimentos_fiado"
    )
    # Recebeu em dinheiro com o caixa aberto: esse dinheiro está na gaveta.
    turno = models.ForeignKey(
        "vendas.Turno",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="recebimentos_fiado",
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.cliente} pagou R$ {self.valor}"
