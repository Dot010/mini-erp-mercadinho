# 0001. As regras de negócio moram em `services.py`

**Situação:** aceita

## Contexto
Uma venda mexe em várias tabelas: cria a venda e os itens, dá baixa no estoque, registra a movimentação e, no totem, usa a liberação do funcionário. Essa regra é chamada pela API, pelo admin, pelos testes e pelo comando da demo.

## Decisão
Cada regra é uma função em `services.py` (`registrar_venda`, `registrar_movimentacao`, `liberar_chamado`...), com `transaction.atomic` e `select_for_update`. As views só recebem o pedido, chamam o serviço e respondem.

## Consequências
- A regra vale igual em qualquer porta de entrada, e é testada sem HTTP.
- Duas vendas ao mesmo tempo não deixam o estoque negativo (trava na linha do produto).
- Preço: é preciso disciplina para não "atalhar" com `produto.estoque -= 1` numa view.
