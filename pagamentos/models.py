from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class Pagamento(models.Model):
    """Uma cobrança de Pix ou cartão. A venda só nasce quando ela é aprovada.

    É uma máquina de status, igual ao Chamado e ao Relatorio:
    pendente -> aprovado | recusado | cancelado | expirado
    """

    class Forma(models.TextChoices):
        PIX = "pix", "Pix"
        CARTAO = "cartao", "Cartão"

    class Status(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        APROVADO = "aprovado", "Aprovado"
        RECUSADO = "recusado", "Recusado"
        CANCELADO = "cancelado", "Cancelado"
        EXPIRADO = "expirado", "Expirado"

    operador = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pagamentos"
    )
    forma = models.CharField(max_length=6, choices=Forma.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE)
    valor = models.DecimalField(max_digits=10, decimal_places=2)
    # O "pedido": os itens e o resto da venda, guardados até o pagamento ser aprovado.
    pedido = models.JSONField()
    desconto = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    desconto_autorizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    cpf = models.CharField(max_length=11, blank=True)
    provedor = models.CharField(max_length=20)
    id_externo = models.CharField(max_length=64, blank=True, db_index=True)
    qr_code = models.TextField(blank=True)  # o "Pix copia e cola"
    motivo = models.CharField(max_length=200, blank=True)  # por que foi recusado
    venda = models.OneToOneField(
        "vendas.Venda", on_delete=models.PROTECT, null=True, blank=True, related_name="cobranca"
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    expira_em = models.DateTimeField()

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return f"Pagamento #{self.pk} ({self.get_forma_display()}, {self.status})"

    @property
    def vencido(self):
        return self.status == self.Status.PENDENTE and timezone.now() >= self.expira_em
