import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from contas.demo import EQUIPE, criar_historico, popular


class Command(BaseCommand):
    help = "Cria a equipe e os produtos de exemplo (no seu PC ou na demo)."

    def add_arguments(self, parser):
        parser.add_argument("--senha", required=True, help="Senha dos 4 usuários")
        parser.add_argument(
            "--historico", action="store_true", help="Cria também 30 dias de vendas de exemplo"
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and os.getenv("PERMITIR_DEMO") != "True":
            raise CommandError("Só roda com DEBUG=True ou PERMITIR_DEMO=True.")

        popular(options["senha"])
        if options["historico"]:
            criar_historico()

        self.stdout.write(self.style.SUCCESS("Pronto! Entre com:"))
        for email, _, papel in EQUIPE:
            self.stdout.write(f"  {email}  ({papel})")
