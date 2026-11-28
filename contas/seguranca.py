"""As regras de segurança do login, num lugar só.

1. Conta bloqueada? Recusa, mesmo com a senha certa.
2. Já errou várias vezes e o Turnstile está ligado? Pede o "você é um robô?".
3. Senha errada? Conta o erro e, no limite, bloqueia por alguns minutos.
4. Senha certa? Zera os erros.
"""

import json
import math
from datetime import timedelta
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from django.contrib.auth import authenticate
from django.db.models import F
from django.utils import timezone

from .models import Usuario

TURNSTILE_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


class LoginRecusado(Exception):
    def __init__(self, mensagem, status, captcha=False):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status = status
        self.captcha = captcha


def precisa_captcha(usuario):
    if not settings.TURNSTILE_SECRET or usuario is None:
        return False
    return usuario.tentativas_erradas >= settings.CAPTCHA_DEPOIS_DE


def captcha_valido(resposta, ip):
    """Pergunta à Cloudflare se o desafio foi resolvido por uma pessoa."""
    if not resposta:
        return False
    dados = urlencode(
        {"secret": settings.TURNSTILE_SECRET, "response": resposta, "remoteip": ip or ""}
    ).encode()
    try:
        with urlopen(TURNSTILE_URL, data=dados, timeout=5) as conexao:
            return json.load(conexao).get("success", False)
    except OSError:
        return False


def registrar_erro(usuario):
    # F() soma no banco: duas tentativas ao mesmo tempo não perdem a conta.
    Usuario.objects.filter(pk=usuario.pk).update(tentativas_erradas=F("tentativas_erradas") + 1)
    usuario.refresh_from_db(fields=["tentativas_erradas"])

    limite = settings.BLOQUEIO_DEPOIS_DE
    if limite and usuario.tentativas_erradas >= limite:
        usuario.bloqueado_ate = timezone.now() + timedelta(minutes=settings.BLOQUEIO_MINUTOS)
        usuario.tentativas_erradas = 0
        usuario.save(update_fields=["bloqueado_ate", "tentativas_erradas"])


def zerar_erros(usuario):
    if usuario.tentativas_erradas or usuario.bloqueado_ate:
        usuario.tentativas_erradas = 0
        usuario.bloqueado_ate = None
        usuario.save(update_fields=["tentativas_erradas", "bloqueado_ate"])


def entrar(request, email, senha, captcha=""):
    usuario = Usuario.objects.filter(email__iexact=email).first()
    agora = timezone.now()

    if usuario and usuario.bloqueado_ate and usuario.bloqueado_ate > agora:
        minutos = math.ceil((usuario.bloqueado_ate - agora).total_seconds() / 60)
        raise LoginRecusado(
            f"Conta bloqueada por segurança. Tente de novo em {minutos} min.", 423
        )

    if precisa_captcha(usuario) and not captcha_valido(captcha, request.META.get("REMOTE_ADDR")):
        raise LoginRecusado("Confirme que você não é um robô.", 400, captcha=True)

    autenticado = authenticate(request, email=email, password=senha)
    if autenticado is None:
        if usuario:
            registrar_erro(usuario)
        raise LoginRecusado("E-mail ou senha inválidos.", 401, captcha=precisa_captcha(usuario))

    zerar_erros(autenticado)
    return autenticado
