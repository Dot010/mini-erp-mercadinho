# Changelog

As mudanças de cada versão. Formato inspirado no [Keep a Changelog](https://keepachangelog.com/pt-BR/), com versões no padrão [SemVer](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Adicionado
- Estoque completo: custo, categoria, unidade, descrição, validade e estoque mínimo; lucro e margem nos relatórios; gráficos de rosca e colunas; detalhe do produto e etiqueta de gôndola.
- Compras: fornecedores com CNPJ validado e importação de NF-e (XML) com prévia, entrada no estoque, custo atualizado e proteção contra XML malicioso e nota repetida.
- Equipe pela tela (cadastrar, mudar papel, desativar) e "Minha conta" (trocar senha e PIN).
- Caixa de verdade: turno com fundo de troco, sangria e fechamento com conferência; troco; desconto com PIN do dono (máx. 30%); busca pelo nome; tela travada com PIN.
- Testes no front (Vitest + Testing Library) e teste de ponta a ponta (Playwright) no CI.
- Documentação da API em `/api/docs/` e saúde em `/api/health/`.
- Login blindado: token que expira em 8 horas, bloqueio de conta depois de 5 erros, "você é um robô?" opcional (Turnstile).
- O sistema inteiro no Docker (`docker compose --profile completo`).
- Demo com 30 dias de vendas de exemplo.
- `migrate` automático do banco da demo depois de cada merge com migrations.
- Sentry opcional, ADRs, licença MIT e README em inglês.

### Corrigido
- Totem: "1 item" no singular, destaque do produto que saiu do carrinho e chamado que sobrava.
- Nome acessível do campo de senha.
- Painel legível no celular.

## [1.1.0] - 2026-11-28
### Segurança
- CSV protegido contra fórmulas; limite de pedidos na API toda e contagem regressiva no login; Sair apaga o token; volta ao login no 401; período máximo de 1 ano nos relatórios.
### Demo
- Botões "entrar como" e reset diário da demo.
### Qualidade
- Ruff no CI e hook `useCarrinho`.

## [1.0.0]
- Primeira versão completa: papéis, estoque com histórico, vendas, API, caixa, totem com conferência +18, painel, relatórios com Celery, CI e deploy na Vercel.
