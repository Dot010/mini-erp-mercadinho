from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


def so_numeros(texto):
    return "".join(c for c in texto if c.isdigit())


def cnpj_valido(cnpj):
    """Confere os 2 dígitos verificadores do CNPJ (a mesma conta da Receita)."""
    numeros = so_numeros(cnpj)
    if len(numeros) != 14 or numeros == numeros[0] * 14:
        return False

    def digito(base, pesos):
        resto = sum(int(n) * p for n, p in zip(base, pesos, strict=True)) % 11
        return "0" if resto < 2 else str(11 - resto)

    pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    primeiro = digito(numeros[:12], pesos)
    segundo = digito(numeros[:12] + primeiro, [6, *pesos])
    return numeros[12:] == primeiro + segundo


def validar_cnpj(cnpj):
    if not cnpj_valido(cnpj):
        raise ValidationError("CNPJ inválido.")


class Fornecedor(models.Model):
    nome = models.CharField(max_length=120)
    cnpj = models.CharField("CNPJ", max_length=14, unique=True, validators=[validar_cnpj])
    telefone = models.CharField(max_length=20, blank=True)
    email = models.EmailField("e-mail", blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]
        verbose_name_plural = "fornecedores"

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        self.cnpj = so_numeros(self.cnpj)  # guarda só os 14 números
        super().save(*args, **kwargs)


class NotaFiscal(models.Model):
    """Uma NF-e de compra já importada.

    A chave de acesso é única: a mesma nota não entra duas vezes no estoque.
    """

    chave = models.CharField("chave de acesso", max_length=44, unique=True)
    numero = models.CharField(max_length=20)
    fornecedor = models.ForeignKey(Fornecedor, on_delete=models.PROTECT, related_name="notas")
    total = models.DecimalField(max_digits=12, decimal_places=2)
    importada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    importada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-importada_em"]
        verbose_name = "nota fiscal"
        verbose_name_plural = "notas fiscais"

    def __str__(self):
        return f"NF {self.numero} ({self.fornecedor})"
