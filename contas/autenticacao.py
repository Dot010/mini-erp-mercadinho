from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


def token_expirou(token):
    validade = timedelta(hours=settings.TOKEN_EXPIRA_HORAS)
    return token.created < timezone.now() - validade


class TokenQueExpira(TokenAuthentication):
    """O token do DRF, mas que vale só por um turno (TOKEN_EXPIRA_HORAS).

    Um token esquecido num computador do mercado deixa de funcionar sozinho.
    """

    def authenticate_credentials(self, key):
        usuario, token = super().authenticate_credentials(key)
        if token_expirou(token):
            token.delete()
            raise AuthenticationFailed("Sua sessão expirou. Entre de novo.")
        return usuario, token
