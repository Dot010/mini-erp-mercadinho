import hmac
import os

from django.conf import settings
from django.contrib.auth.models import update_last_login
from django.contrib.auth.password_validation import validate_password
from django.http import Http404, JsonResponse
from django.views.decorators.http import require_GET
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from vendas.services import dono_pelo_pin

from .autenticacao import token_expirou
from .demo import EQUIPE, SENHA_DEMO, resetar
from .models import Usuario
from .permissoes import SoDono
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

        update_last_login(None, usuario)  # o login por token não faz isso sozinho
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


class MeuPinSerializer(serializers.Serializer):
    senha = serializers.CharField(write_only=True)
    pin = serializers.RegexField(
        r"^\d{4,6}$", error_messages={"invalid": "O PIN tem de 4 a 6 números."}
    )


class MeuPinView(APIView):
    """Define (ou troca) o próprio PIN. Pede a senha, para ninguém trocar o PIN de outro."""

    throttle_scope = "pin"

    @extend_schema(request=MeuPinSerializer, responses={204: None})
    def post(self, request):
        if demo_travada(request.user):
            return RECUSA_DEMO
        entrada = MeuPinSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        if not request.user.check_password(entrada.validated_data["senha"]):
            return Response({"detail": "Senha errada."}, status=status.HTTP_403_FORBIDDEN)
        request.user.definir_pin(entrada.validated_data["pin"])
        request.user.save(update_fields=["pin"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConferirPinSerializer(serializers.Serializer):
    pin = serializers.CharField()
    de = serializers.ChoiceField(choices=["eu", "dono"], default="eu")


class ConferirPinView(APIView):
    """Confere um PIN: o meu (destravar a tela) ou o de um dono (autorizar algo).

    Um PIN de 4 números tem só 10 mil combinações: o limite de 5 tentativas por
    minuto (throttle_scope "pin") é o que torna o chute inviável.
    """

    throttle_scope = "pin"

    @extend_schema(request=ConferirPinSerializer, responses={204: None})
    def post(self, request):
        entrada = ConferirPinSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        pin = entrada.validated_data["pin"]
        if entrada.validated_data["de"] == "eu":
            certo = request.user.confere_pin(pin)
        else:
            certo = dono_pelo_pin(pin) is not None
        if not certo:
            return Response({"detail": "PIN errado."}, status=status.HTTP_403_FORBIDDEN)
        return Response(status=status.HTTP_204_NO_CONTENT)


EMAILS_DEMO = {email for email, _, _ in EQUIPE}


def demo_travada(usuario):
    """Na demo pública, as 4 contas de exemplo não podem ter senha, PIN, papel ou status
    trocados: senão um visitante estragaria a demo para os próximos até o reset."""
    return settings.PROTEGER_DEMO and usuario.email in EMAILS_DEMO


RECUSA_DEMO = Response(
    {"detail": "Na demonstração, isso fica travado para as contas de exemplo."},
    status=status.HTTP_403_FORBIDDEN,
)


class TrocarSenhaSerializer(serializers.Serializer):
    atual = serializers.CharField(write_only=True)
    nova = serializers.CharField(write_only=True)

    def validate_nova(self, nova):
        validate_password(nova, self.context["request"].user)
        return nova


class TrocarSenhaView(APIView):
    """Troca a própria senha. Derruba as outras sessões e devolve um token novo."""

    throttle_scope = "login"

    @extend_schema(
        request=TrocarSenhaSerializer,
        responses=inline_serializer("NovoToken", {"token": serializers.CharField()}),
    )
    def post(self, request):
        if demo_travada(request.user):
            return RECUSA_DEMO
        entrada = TrocarSenhaSerializer(data=request.data, context={"request": request})
        entrada.is_valid(raise_exception=True)
        if not request.user.check_password(entrada.validated_data["atual"]):
            return Response({"detail": "A senha atual está errada."}, status=403)
        request.user.set_password(entrada.validated_data["nova"])
        request.user.save(update_fields=["password"])
        Token.objects.filter(user=request.user).delete()
        return Response({"token": Token.objects.create(user=request.user).key})


class MembroSerializer(serializers.ModelSerializer):
    senha = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Usuario
        fields = ["id", "email", "first_name", "papel", "is_active", "last_login", "senha"]
        read_only_fields = ["last_login"]

    def validate(self, dados):
        if self.instance is None and not dados.get("senha"):
            raise serializers.ValidationError({"senha": "Defina uma senha provisória."})
        if dados.get("senha"):
            validate_password(dados["senha"])
        return dados

    def create(self, dados):
        senha = dados.pop("senha")
        return Usuario.objects.create_user(password=senha, **dados)

    def update(self, membro, dados):
        dados.pop("senha", None)  # a senha de outra pessoa não se troca por aqui
        return super().update(membro, dados)


class EquipeViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """O dono cuida da equipe pela tela: cadastra, muda o papel e desativa."""

    serializer_class = MembroSerializer
    permission_classes = [SoDono]
    queryset = Usuario.objects.order_by("-is_active", "first_name")
    http_method_names = ["get", "post", "patch"]

    def perform_update(self, serializer):
        membro = serializer.instance
        if membro == self.request.user:
            raise PermissionDenied("Você não pode mudar o próprio papel nem se desativar.")
        if demo_travada(membro):
            raise PermissionDenied(RECUSA_DEMO.data["detail"])
        serializer.save()
