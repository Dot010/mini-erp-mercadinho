# 0007. O pagamento só vale quando o banco confirma

**Situação:** aceita

## Contexto
Com Pix e cartão, a venda não pode nascer antes de o dinheiro entrar. O banco avisa por um webhook, uma rota pública que qualquer pessoa na internet consegue chamar.

## Decisão
- A cobrança (`Pagamento`) nasce `pendente`, e a venda só é criada na aprovação, uma vez só (idempotente, com `select_for_update`).
- O provedor fica atrás de uma interface (padrão Strategy): `simulado` na demo e nos testes, `mercadopago` com as credenciais.
- O webhook confere a assinatura HMAC com o segredo e **não acredita no corpo do aviso**: pergunta o status para a API do Mercado Pago.
- Se o aviso atrasar, a tela também pergunta ao banco, no máximo a cada 5 segundos por cobrança.
- O cartão continua simulado: a maquininha (Point) só funciona com o aparelho.

## Consequências
- Um "pagou!" forjado não cria venda, e um aviso repetido não vende duas vezes.
- Preço: uma chamada a mais para o banco em cada aviso, e a demo pública segue no simulado.
