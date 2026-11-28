from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def saude(request):
    """Responde se a API está viva e se consegue falar com o banco.

    Serve para monitoramento (ex.: UptimeRobot) e para conferir um deploy.
    É uma view comum do Django: não precisa de login nem conta no limite de pedidos.
    """
    try:
        connection.ensure_connection()
    except Exception:
        return JsonResponse({"status": "erro", "banco": "fora do ar"}, status=503)
    return JsonResponse({"status": "ok", "banco": "ok"})
