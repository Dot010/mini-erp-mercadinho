from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from estoque.models import QUANTIDADE, Produto
from estoque.services import valor_do_item

from .documentos import validar_cpf


class Turno(models.Model):
    """Um turno do caixa: abre com o fundo de troco e fecha com a conferência do dinheiro."""

    caixa = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="turnos"
    )
    fundo = models.DecimalField(
        "fundo de troco", max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    aberto_em = models.DateTimeField(auto_now_add=True)
    fechado_em = models.DateTimeField(null=True, blank=True)
    esperado = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    contado = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ["-aberto_em"]
        constraints = [
            # No máximo um turno aberto por pessoa: o banco garante.
            models.UniqueConstraint(
                fields=["caixa"],
                condition=models.Q(fechado_em__isnull=True),
                name="um_turno_aberto_por_caixa",
            )
        ]

    def __str__(self):
        return f"Turno #{self.pk} de {self.caixa}"

    @property
    def diferenca(self):
        if self.contado is None or self.esperado is None:
            return None
        return self.contado - self.esperado


class Sangria(models.Model):
    """Dinheiro tirado da gaveta no meio do turno (ex.: levar ao cofre)."""

    turno = models.ForeignKey(Turno, on_delete=models.PROTECT, related_name="sangrias")
    valor = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    motivo = models.CharField(max_length=120, blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criada_em"]

    def __str__(self):
        return f"Sangria de R$ {self.valor} no turno #{self.turno_id}"


class Venda(models.Model):
    class Pagamento(models.TextChoices):
        DINHEIRO = "dinheiro", "Dinheiro"
        CARTAO = "cartao", "Cartão"
        PIX = "pix", "Pix"
        FIADO = "fiado", "Fiado"

    class Status(models.TextChoices):
        FINALIZADA = "finalizada", "Finalizada"
        CANCELADA = "cancelada", "Cancelada"

    operador = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="vendas"
    )
    pagamento = models.CharField(max_length=8, choices=Pagamento.choices)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.FINALIZADA
    )
    total = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00"), editable=False
    )
    criada_em = models.DateTimeField(auto_now_add=True)
    turno = models.ForeignKey(
        Turno, on_delete=models.PROTECT, null=True, blank=True, related_name="vendas"
    )
    desconto = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    desconto_autorizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="descontos_autorizados",
    )
    # CPF na nota (opcional, só números). Não é nota fiscal: é para o comprovante.
    cpf = models.CharField("CPF", max_length=11, blank=True, validators=[validar_cpf])
    # No dinheiro: quanto o cliente entregou. O troco é recebido - total.
    recebido = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    # No fiado: quem levou e vai pagar depois.
    cliente = models.ForeignKey(
        "fiado.Cliente", on_delete=models.PROTECT, null=True, blank=True, related_name="compras"
    )

    class Meta:
        ordering = ["-criada_em"]

    def __str__(self):
        return f"Venda #{self.pk}"


class ItemVenda(models.Model):
    venda = models.ForeignKey(Venda, on_delete=models.CASCADE, related_name="itens")
    produto = models.ForeignKey(
        Produto, on_delete=models.PROTECT, related_name="itens_vendidos"
    )
    quantidade = models.DecimalField(**QUANTIDADE, validators=[MinValueValidator(Decimal("0.001"))])
    preco_unitario = models.DecimalField("preço unitário", max_digits=10, decimal_places=2)
    # O custo do dia da venda, igual ao preço: se o custo mudar amanhã, o lucro de hoje não muda.
    custo_unitario = models.DecimalField(
        "custo unitário", max_digits=10, decimal_places=2, default=Decimal("0.00")
    )

    class Meta:
        verbose_name = "item"
        verbose_name_plural = "itens"

    def __str__(self):
        return f"{self.quantidade.normalize():f}x {self.produto}"

    @property
    def subtotal(self):
        return valor_do_item(self.preco_unitario, self.quantidade)


class Chamado(models.Model):
    class Status(models.TextChoices):
        ABERTO = "aberto", "Aberto"
        LIBERADO = "liberado", "Liberado"
        USADO = "usado", "Usado"
        CANCELADO = "cancelado", "Cancelado"

    totem = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="chamados",
    )
    motivo = models.CharField(max_length=200)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ABERTO,
    )
    liberado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="chamados_liberados",
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    liberado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["criado_em"]

    def __str__(self):
        return f"Chamado #{self.pk} ({self.get_status_display()})"
