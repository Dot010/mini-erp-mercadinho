# 0003. Relatórios em segundo plano com Celery e `on_commit`

**Situação:** aceita

## Contexto
Um relatório de um ano inteiro pode demorar. Dentro da requisição, a tela congelaria e o servidor poderia desistir (timeout).

## Decisão
O pedido é salvo como `pendente` e a tarefa `gerar_relatorio` vai para a fila (Redis) com `transaction.on_commit`. Ela recebe só o `id`. A tela pergunta a cada 2 segundos enquanto houver relatório pendente.

## Consequências
- A API responde na hora, e o trabalho pesado não trava ninguém.
- `on_commit` evita que o worker procure um relatório que o banco ainda não confirmou.
- Preço: mais duas peças para ligar (Redis e worker). Na demo gratuita, `CELERY_TASK_ALWAYS_EAGER=True` faz a tarefa na hora, sem fila.
