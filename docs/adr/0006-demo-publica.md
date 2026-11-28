# 0006. Uma demo pública com senha conhecida

**Situação:** aceita

## Contexto
Quem avalia o projeto tem poucos minutos e não deve precisar se cadastrar.

## Decisão
A senha `mercadinho-demo` é pública no README e há botões "entrar como". Para isso ser seguro:
- o dono da demo **não** é admin do Django;
- o bloqueio de conta fica desligado (`BLOQUEIO_DEPOIS_DE=0`), senão qualquer visitante trancaria a Bia;
- um Cron Job da Vercel volta tudo ao começo todo dia, com 30 dias de vendas de exemplo; a rota só existe com `CRON_SECRET` e confere o segredo com `hmac.compare_digest`.

## Consequências
- A demo está sempre apresentável, sem trabalho manual.
- Preço: durante o dia, um visitante pode bagunçar os dados até o próximo reset.
