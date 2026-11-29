# Changelog

As mudanças de cada versão. Formato inspirado no [Keep a Changelog](https://keepachangelog.com/pt-BR/), com versões no padrão [SemVer](https://semver.org/lang/pt-BR/).

## [Não lançado]

## [3.0.0] - 2026-11-29

### Adicionado
- Pagamentos com Pix e cartão: a venda só nasce quando o pagamento é aprovado. QR Code do Pix (padrão BR Code do Banco Central) que vence em 5 minutos, maquininha simulada, recusa com "Tentar de novo" e "Pagar com Pix". Na demo, botões "Simular aprovado/recusado" fazem o papel do banco.
- CPF na nota (opcional, com dígito verificador conferido) no caixa e no totem, e comprovante para imprimir com o CPF mascarado e o aviso "não é documento fiscal".
- Produtos por peso: estoque e vendas em kg com gramas, leitura da etiqueta da balança (EAN-13 com o peso dentro) no caixa e no totem, código na balança no cadastro.
- Fiado: caderneta de clientes com limite, "Fiado" no caixa, tela com quem deve e o extrato, receber pagamento (em dinheiro entra na gaveta) e "fiado a receber" no painel.
- Demo com banana, queijo e tomate por kg e três clientes na caderneta.
- Pix de verdade pelo Mercado Pago (opcional, `PAGAMENTO_PROVEDOR=mercadopago`): cobrança com chave de idempotência, webhook com assinatura HMAC, status confirmado na API do banco e consulta de reserva a cada 5 s.
- Assistente com IA (opcional, `ANTHROPIC_API_KEY`): "Pergunte ao Balcão" no painel do dono e "Não achei o código" no totem, com ferramentas só de leitura, limite por dia e por minuto.
- ADRs 0007 (pagamento confirmado na fonte) e 0008 (IA só com ferramentas de leitura).

### Corrigido
- Relatório: "Entradas × saídas" com quilos aparecia como "673.357" (parecia 673 mil); agora sai "673,357".

### Documentação
- Prints das telas e GIF do caixa no README.

## [1.5.0] - 2026-11-29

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
