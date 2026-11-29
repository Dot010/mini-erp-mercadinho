from django.core.exceptions import ValidationError


def so_numeros(texto):
    return "".join(c for c in texto if c.isdigit())


def cpf_valido(cpf):
    """Confere os 2 dígitos verificadores do CPF (a conta da Receita)."""
    numeros = so_numeros(cpf)
    if len(numeros) != 11 or numeros == numeros[0] * 11:
        return False
    for tamanho in (9, 10):
        pesos = range(tamanho + 1, 1, -1)  # 10, 9, ..., 2 e depois 11, 10, ..., 2
        soma = sum(int(n) * peso for n, peso in zip(numeros[:tamanho], pesos, strict=True))
        digito = (soma * 10) % 11 % 10
        if digito != int(numeros[tamanho]):
            return False
    return True


def validar_cpf(cpf):
    if cpf and not cpf_valido(cpf):
        raise ValidationError("CPF inválido.")


def mascarar_cpf(cpf):
    """No comprovante aparece só o meio: ***.456.789-**. Menos dado pessoal exposto (LGPD)."""
    if len(cpf) != 11:
        return ""
    return f"***.{cpf[3:6]}.{cpf[6:9]}-**"
