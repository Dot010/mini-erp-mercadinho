"""A conversa com a IA, com "tool calling" (chamada de ferramentas).

A IA não tem acesso ao banco. Ela só pode PEDIR para rodar uma das ferramentas que
nós escolhemos (funções Python só de leitura). Quem roda é o nosso código, e a IA
recebe o resultado como texto. Assim, preço e estoque sempre vêm do banco, e a IA
não consegue mudar nada, por mais que alguém peça (prompt injection).

O ciclo:
  1. mandamos a pergunta + a lista de ferramentas;
  2. a IA responde "quero rodar a ferramenta X com estes dados" (tool_use);
  3. rodamos, devolvemos o resultado (tool_result) e voltamos ao 1;
  4. quando ela responde só com texto, acabou.
"""

import json
from dataclasses import dataclass

import anthropic
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.utils import timezone

MAX_VOLTAS = 5  # um teto: a IA não fica chamando ferramentas para sempre


class IADesligada(Exception):
    pass


class LimiteDoDia(Exception):
    pass


class IAForaDoAr(Exception):
    pass


@dataclass
class Ferramenta:
    nome: str
    descricao: str
    parametros: dict  # JSON Schema dos dados que a IA precisa mandar
    funcao: object

    def para_api(self):
        return {
            "name": self.nome,
            "description": self.descricao,
            "input_schema": {"type": "object", **self.parametros},
        }


def ligada():
    return bool(settings.ANTHROPIC_API_KEY)


def gastar_uma_pergunta():
    """Cada pergunta custa dinheiro: no máximo IA_LIMITE_DIA por dia, somando todo mundo."""
    chave = f"ia:perguntas:{timezone.localdate()}"
    cache.add(chave, 0, 60 * 60 * 26)
    if cache.incr(chave) > settings.IA_LIMITE_DIA:
        raise LimiteDoDia()


def _como_dict(bloco):
    if bloco.type == "text":
        return {"type": "text", "text": bloco.text}
    if bloco.type == "tool_use":
        return {"type": "tool_use", "id": bloco.id, "name": bloco.name, "input": bloco.input}
    return None


def _rodar(ferramenta, dados):
    if ferramenta is None:
        return {"erro": "Essa ferramenta não existe."}
    try:
        return ferramenta.funcao(**dados)
    except (TypeError, ValueError, ValidationError) as erro:
        # O erro volta para a IA, que pode tentar de novo com outros dados.
        return {"erro": str(erro)}


def conversar(sistema, pergunta, ferramentas, cliente=None):
    """Devolve (resposta em texto, nomes das ferramentas usadas)."""
    if not ligada():
        raise IADesligada()
    gastar_uma_pergunta()
    cliente = cliente or anthropic.Anthropic(
        api_key=settings.ANTHROPIC_API_KEY, timeout=25, max_retries=1
    )
    por_nome = {f.nome: f for f in ferramentas}
    mensagens = [{"role": "user", "content": pergunta}]
    usadas = []

    for _ in range(MAX_VOLTAS):
        try:
            resposta = cliente.messages.create(
                model=settings.IA_MODELO,
                max_tokens=700,
                system=sistema,
                tools=[f.para_api() for f in ferramentas],
                messages=mensagens,
            )
        except anthropic.APIError as erro:
            raise IAForaDoAr() from erro

        blocos = [b for b in map(_como_dict, resposta.content) if b]
        mensagens.append({"role": "assistant", "content": blocos})
        pedidos = [b for b in blocos if b["type"] == "tool_use"]
        if resposta.stop_reason != "tool_use" or not pedidos:
            texto = "".join(b["text"] for b in blocos if b["type"] == "text").strip()
            return texto, usadas

        resultados = []
        for pedido in pedidos:
            usadas.append(pedido["name"])
            saida = _rodar(por_nome.get(pedido["name"]), pedido["input"])
            resultados.append(
                {
                    "type": "tool_result",
                    "tool_use_id": pedido["id"],
                    "content": json.dumps(saida, ensure_ascii=False, default=str),
                }
            )
        mensagens.append({"role": "user", "content": resultados})

    return "Não consegui responder agora. Tente perguntar de outro jeito.", usadas
