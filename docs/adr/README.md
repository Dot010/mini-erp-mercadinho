# Decisões de arquitetura (ADRs)

Um ADR (Architecture Decision Record) guarda **uma decisão importante**: o contexto, o que foi decidido e o preço dessa escolha. Serve para quem chega depois (ou para você daqui a seis meses) entender o *porquê*, e não só o *o quê*.

| # | Decisão |
|---|---|
| [0001](0001-regras-em-services.md) | As regras de negócio moram em `services.py` |
| [0002](0002-token-no-lugar-de-sessao.md) | Login por token, que expira em 8 horas |
| [0003](0003-relatorios-com-celery.md) | Relatórios em segundo plano com Celery e `on_commit` |
| [0004](0004-dinheiro-em-centavos.md) | No front, dinheiro em centavos inteiros |
| [0005](0005-vercel-services.md) | Front e API no mesmo domínio com Vercel Services |
| [0006](0006-demo-publica.md) | Uma demo pública com senha conhecida |
