import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


SECRET_KEY = os.getenv("SECRET_KEY")

DEBUG = os.getenv("DEBUG", "False") == "True"
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "").split(",")


for host in (os.getenv("VERCEL_URL"), os.getenv("VERCEL_PROJECT_PRODUCTION_URL")):
    if host:
        ALLOWED_HOSTS.append(host)

CSRF_TRUSTED_ORIGINS = [o for o in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if o]

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # HSTS: o navegador lembra por 1 hora que este site só abre com https.
    SECURE_HSTS_SECONDS = 3600

# A Vercel já manda todo http para https antes de chegar ao Django,
# então o SECURE_SSL_REDIRECT seria repetido (e quebraria os testes, que usam http).
# O site mora em *.vercel.app, que não é nosso: não dá para pedir HSTS para os
# subdomínios nem entrar na lista de pré-carregamento dos navegadores.
SILENCED_SYSTEM_CHECKS = ["security.W008", "security.W005", "security.W021"]


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "drf_spectacular",
    "contas",
    "estoque",
    "vendas",
    "relatorios",
    "compras",
    "pagamentos",
    "fiado",
    "assistente",
]

AUTH_USER_MODEL = "contas.Usuario"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "contas.autenticacao.TokenQueExpira",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.ScopedRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "login": "5/min",
        "pin": "5/min",
        "ia": "10/min",
        "user": "300/min",
        "anon": "30/min",
    },
    "EXCEPTION_HANDLER": "config.excecoes.tratar_excecoes",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

CORS_ALLOWED_ORIGINS = os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173").split(",")

CORS_EXPOSE_HEADERS = ["Retry-After"]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": os.getenv("SQL_ENGINE", "django.db.backends.sqlite3"),
        "NAME": os.getenv("SQL_DATABASE", BASE_DIR / "db.sqlite3"),
        "USER": os.getenv("SQL_USER", ""),
        "PASSWORD": os.getenv("SQL_PASSWORD", ""),
        "HOST": os.getenv("SQL_HOST", ""),
        "PORT": os.getenv("SQL_PORT", ""),
    }
}


if os.getenv("DATABASE_URL"):
    DATABASES["default"] = dj_database_url.config(conn_max_age=600)


AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "pt-br"

TIME_ZONE = "America/Sao_Paulo"

USE_I18N = True

USE_TZ = True


# O sistema ainda não manda e-mail. No PC, um e-mail "enviado" aparece no terminal.
if DEBUG:
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.console.EmailBackend",
        },
    }

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_TIMEZONE = TIME_ZONE

CELERY_TASK_ALWAYS_EAGER = os.getenv("CELERY_TASK_ALWAYS_EAGER", "False") == "True"

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

SPECTACULAR_SETTINGS = {
    "TITLE": "Balcão: API do Mini ERP do Mercadinho",
    "DESCRIPTION": "Entre em /api/login/, copie o token e clique em Authorize: Token <seu-token>.",
    "VERSION": "1.2.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Dois campos "pagamento" com opções diferentes (a venda aceita dinheiro; a cobrança,
    # só Pix e cartão). Sem nomes próprios, a documentação inventaria "Pagamento371Enum".
    "ENUM_NAME_OVERRIDES": {
        "FormaDePagamentoEnum": "vendas.models.Venda.Pagamento",
        "FormaDeCobrancaEnum": "pagamentos.models.Pagamento.Forma",
    },
}

# Segurança do login
TOKEN_EXPIRA_HORAS = int(os.getenv("TOKEN_EXPIRA_HORAS", "8"))  # um turno
BLOQUEIO_DEPOIS_DE = int(os.getenv("BLOQUEIO_DEPOIS_DE", "5"))  # 0 desliga (na demo)
BLOQUEIO_MINUTOS = 15
CAPTCHA_DEPOIS_DE = 3
TURNSTILE_SECRET = os.getenv("TURNSTILE_SECRET", "")  # vazio = sem "você é um robô?"
# Na demo pública: as contas de exemplo não podem ter senha, PIN, papel ou status trocados.
PROTEGER_DEMO = os.getenv("PROTEGER_DEMO", "False") == "True"

# Quem cobra o Pix: "simulado" (padrão) ou "mercadopago" (padrão Strategy).
PAGAMENTO_PROVEDOR = os.getenv("PAGAMENTO_PROVEDOR", "simulado")
MERCADOPAGO_ACCESS_TOKEN = os.getenv("MERCADOPAGO_ACCESS_TOKEN", "")
MERCADOPAGO_WEBHOOK_SECRET = os.getenv("MERCADOPAGO_WEBHOOK_SECRET", "")
# O endereço do webhook: https://SEU-SITE/api/pagamentos/webhook/mercadopago/
MERCADOPAGO_URL_AVISO = os.getenv("MERCADOPAGO_URL_AVISO", "")
MERCADOPAGO_EMAIL_PAGADOR = os.getenv("MERCADOPAGO_EMAIL_PAGADOR", "comprador@exemplo.com")

# Assistente com IA: desligado sem a chave. O limite por dia segura o custo.
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
IA_MODELO = os.getenv("IA_MODELO", "claude-haiku-5-5")
IA_LIMITE_DIA = int(os.getenv("IA_LIMITE_DIA", "200"))

# Sentry: avisa por e-mail quando der erro 500 em produção, com o passo a passo do erro.
# Desligado até existir a variável SENTRY_DSN (conta grátis em sentry.io).
if os.getenv("SENTRY_DSN"):
    import sentry_sdk

    sentry_sdk.init(
        dsn=os.getenv("SENTRY_DSN"),
        environment=os.getenv("VERCEL_ENV", "local"),
        # Por padrão, o Sentry 3 não manda dados pessoais (e-mail, IP) dos usuários.
        traces_sample_rate=0.0,  # só erros, sem medir desempenho (cabe no plano grátis)
    )
