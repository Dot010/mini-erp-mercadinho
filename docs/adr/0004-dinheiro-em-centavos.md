# 0004. No front, dinheiro em centavos inteiros

**Situação:** aceita

## Contexto
No JavaScript, `0.1 + 0.2` dá `0.30000000000000004`. Somar preços em número quebrado erra centavos.

## Decisão
O back usa `Decimal` e manda o valor como texto (`"27.90"`). O front converte para centavos inteiros (`paraCentavos`) antes de qualquer conta e só formata (`reais`) na hora de mostrar.

## Consequências
- O total do carrinho bate sempre com o da API.
- Preço: toda conta no front precisa lembrar de converter. Há testes para isso (`dinheiro.test.ts`).
