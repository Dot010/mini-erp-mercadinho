from rest_framework import serializers

from .models import Usuario


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    # Só é pedido depois de algumas senhas erradas, e só se o Turnstile estiver ligado.
    captcha = serializers.CharField(required=False, allow_blank=True, write_only=True)


class UsuarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Usuario
        fields = ["id", "email", "first_name", "papel"]