import hmac
import os

from django.http import Http404, JsonResponse
from django.views.decorators.http import require_GET
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .autenticacao import token_expirou
from .demo import SENHA_DEMO, resetar
from .seguranca import LoginRecusado, entrar
from .serializers import LoginSerializer, UsuarioSerializer


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "login"

    @extend_schema(
        request=LoginSerializer,
        responses=inline_serializer(
            "LoginResposta",
            {"token": serializers.CharField(), "usuario": UsuarioSerializer()},
        ),
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dados = serializer.validated_data

        try:
            usuario = entrar(request, dados["email"], dados["password"], dados.get("captcha", ""))
        except LoginRecusado as recusa:
            return Response(
                {"detail": recusa.mensagem, "captcha": recusa.captcha}, status=recusa.status
            )

        # Reaproveita o token do turno; se já expirou, troca por um novo.
        token = Token.objects.filter(user=usuario).first()
        if token and token_expirou(token):
            token.delete()
            token = None
        if token is None:
            token = Token.objects.create(user=usuario)
        return Response({"token": token.key, "usuario": UsuarioSerializer(usuario).data})


class EuView(APIView):
    @extend_schema(responses=UsuarioSerializer)
    def get(self, request):
        return Response(UsuarioSerializer(request.user).data)


class SairView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        if request.auth:
            request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@require_GET
def resetar_demo(request):
    """Chamada pela Vercel uma vez por dia (Cron Job) para limpar a demo.

    É uma view comum do Django, sem DRF: quem chama é a Vercel, não um usuário
    com token. A prova de que é a Vercel é o segredo no cabeçalho.
    """
    segredo = os.getenv("CRON_SECRET")
    if not segredo:
        # Sem segredo configurado (no seu PC, por exemplo), a rota "não existe".
        raise Http404

    esperado = f"Bearer {segredo}"
    recebido = request.headers.get("Authorization", "")
    # compare_digest compara sem "vazar" pelo tempo quantas letras acertou.
    if not hmac.compare_digest(recebido.encode(), esperado.encode()):
        return JsonResponse({"detail": "Não autorizado."}, status=401)

    resetar(SENHA_DEMO)
    return JsonResponse({"ok": True})
