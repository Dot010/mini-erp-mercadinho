# 0002. Login por token, que expira em 8 horas

**Situação:** aceita

## Contexto
O front (React) e a API são programas separados, e o totem fica ligado o dia inteiro num aparelho do mercado.

## Decisão
`TokenAuthentication` do DRF, com uma subclasse (`TokenQueExpira`) que recusa tokens com mais de `TOKEN_EXPIRA_HORAS` (8, um turno). O Sair apaga o token no servidor e o front volta ao login em qualquer 401.

## Consequências
- Simples de usar no React e no Swagger (`Authorization: Token ...`).
- Um token esquecido num computador deixa de valer sozinho.
- Preço: o token fica no `localStorage`, que um script malicioso na página conseguiria ler. Por isso a página não usa scripts de terceiros além do Turnstile (opcional).
- Alternativa descartada: JWT. Não precisamos de token sem consulta ao banco, e revogar JWT é mais difícil.
