# Mini ERP do Mercadinho

[![CI](https://github.com/Dot010/mini-erp-mercadinho/actions/workflows/ci.yml/badge.svg)](https://github.com/Dot010/mini-erp-mercadinho/actions/workflows/ci.yml) · 🇺🇸 [Read in English](README.en.md)

Sistema de gestão para um mercadinho de bairro: produtos, estoque, vendas no caixa, totem de autoatendimento, painel do dono e relatórios por período.

**Demo online:** https://mini-erp-lemon.vercel.app (no login, os botões **Dono**, **Caixa**, **Estoquista** e **Totem** entram com um clique)

| Papel | E-mail | Senha |
|---|---|---|
| Dono | `dono@mercadinho.com` | `mercadinho-demo` |
| Caixa | `bia@mercadinho.com` | `mercadinho-demo` |
| Estoquista | `carlos@mercadinho.com` | `mercadinho-demo` |
| Totem | `totem@mercadinho.com` | `mercadinho-demo` |

> A demo roda no plano gratuito da Vercel, com PostgreSQL no Neon. Para caber nele, os relatórios são gerados na própria requisição (`CELERY_TASK_ALWAYS_EAGER`); em produção, eles iriam para um worker do Celery separado. Os dados da demo voltam ao começo todo dia às 6h (horário de Brasília), com 30 dias de vendas de exemplo para o painel e os relatórios. Pode testar à vontade.

**Dicas para testar:**
- O PIN de todos na demo é `1234`: destrava a tela do caixa ("Travar a tela") e, o do Dono, autoriza desconto.
- No caixa, dá para digitar o nome do produto em vez do código (ex.: `caf`), e no dinheiro o troco aparece sozinho.
- Em **Compras**, importe a nota fictícia [`docs/exemplo-nfe.xml`](docs/exemplo-nfe.xml): a prévia mostra o que entra no estoque, e um produto novo é cadastrado com preço sugerido.
- No totem, passe a cerveja (`7890000000006`) para ver a conferência de maiores de 18. Depois, entre como Caixa em outra aba para liberar.
- **Pix e cartão** são simulados: na janela do pagamento, "Simular aprovado" faz o papel do banco.
- **Etiqueta da balança:** digite no caixa ou no totem `2000020003577` (357 g de queijo), `2000010012503` (1,250 kg de banana) ou `2000030008005` (800 g de tomate). O peso vem dentro do código.
- **Fiado:** no caixa, escolha **Fiado** e a cliente **Dona Cida**. Depois, a aba **Fiado** mostra a caderneta e recebe o pagamento.
- Para sair do totem: **Ctrl + Alt + Shift + Q** (não tem botão de sair, de propósito: quem usa é o cliente).

## Telas

![Uma venda no caixa: bipar, etiqueta da balança, Pix e comprovante](docs/telas/caixa.gif)

| | |
|---|---|
| ![Painel do dono](docs/telas/painel.png) **Painel do dono** | ![Relatórios com gráficos](docs/telas/relatorios.png) **Relatórios** |
| ![Caixa com o Pix](docs/telas/caixa-pix.png) **Caixa com o Pix** | ![Totem de autoatendimento](docs/telas/totem.png) **Totem (com produto +18 e por kg)** |
| ![Estoque](docs/telas/estoque.png) **Estoque** | ![Caderneta do fiado](docs/telas/fiado.png) **Fiado** |

## O que o sistema faz

| Papel | Pode fazer |
|---|---|
| **Dono** | tudo, mais cancelar vendas, o painel do dia, os relatórios por período e o download em CSV |
| **Caixa** | vender (inclusive fiado), receber o fiado, ver as próprias vendas e liberar compras de produtos +18 no totem |
| **Estoquista** | cadastrar produtos e registrar entradas e saídas de estoque |
| **Totem** | autoatendimento: o cliente passa os produtos e paga com Pix ou cartão; produtos +18 pedem liberação de um funcionário |

## Stack
- **Back-end:** Python, Django, Django REST Framework, PostgreSQL
- **Tarefas em segundo plano:** Celery e Redis
- **Front-end:** React, TypeScript, Vite
- **Infra:** Docker Compose e GitHub Actions
- **Deploy:** Vercel (front e API no mesmo domínio com Vercel Services) e PostgreSQL no Neon

## Decisões técnicas
- **Estoque sem venda duplicada:** a venda trava a linha do produto no banco (`select_for_update` dentro de `transaction.atomic`), então duas vendas ao mesmo tempo não deixam o estoque negativo.
- **Permissões por papel:** cada rota da API confere o papel do usuário (403 quando não pode).
- **Relatórios fora da requisição:** o pedido é salvo como pendente e o Celery calcula em segundo plano. A task recebe só o id e entra na fila com `transaction.on_commit`, para o worker nunca procurar um relatório que ainda não foi salvo.
- **Pix e cartão como máquina de status:** o pagamento nasce `pendente` e só vira venda quando é `aprovado` (ou morre `recusado`, `cancelado`, `expirado`). Aprovar duas vezes não vende duas vezes (idempotência), e o provedor fica atrás de uma interface (padrão Strategy): hoje o simulado, amanhã um banco de verdade, trocando só a variável `PAGAMENTO_PROVEDOR`.
- **Produtos por peso:** quantidades com 3 casas (`0,357` kg = 357 g); produto por unidade continua só inteiro. A etiqueta da balança é um EAN-13 que começa com 2 e traz o código do produto e o peso, conferida pelo dígito verificador. Preço x peso é arredondado no centavo do mesmo jeito no servidor e na tela (contando em gramas inteiras, para fugir do `0,1 + 0,2` do JavaScript).
- **Pix de verdade (opcional):** com `PAGAMENTO_PROVEDOR=mercadopago`, o Pix sai pela API do Mercado Pago. O webhook confere a assinatura HMAC e não acredita no corpo do aviso: pergunta o status ao banco. A demo pública segue no simulado. Veja o [ADR 0007](docs/adr/0007-pagamento-confirmado-na-fonte.md).
- **Assistente com IA (opcional):** o dono pergunta em português ("quanto vendi de cerveja esta semana?") e o totem ganha o "Não achei o código". A IA usa *tool calling* só com funções de leitura, a tela confere no banco o que ela sugere, e há limite de perguntas por dia. Desligado sem a `ANTHROPIC_API_KEY`. Veja o [ADR 0008](docs/adr/0008-ia-so-com-ferramentas-de-leitura.md).
- **Fiado sem saldo guardado:** o que o cliente deve é sempre "compras fiado - pagamentos", calculado por subconsultas (um JOIN com `Sum` multiplicaria as linhas). O limite é conferido com a linha do cliente travada (`select_for_update`), e o fiado recebido em dinheiro entra na conta da gaveta.
- **CPF na nota com LGPD:** o CPF é conferido pelos dígitos verificadores e só aparece mascarado (`***.982.247-**`) na API e no comprovante.
- **Venda de produto +18 no totem:** a compra só é finalizada depois que um caixa ou o dono libera; a liberação vale para uma compra só.
- **CSV para o Excel brasileiro:** separador `;`, vírgula decimal e BOM UTF-8.
- **Login protegido:** 5 tentativas por minuto no login e limite de pedidos na API toda (429); a tela mostra a contagem regressiva lendo o cabeçalho `Retry-After`.
- **Sessão:** o Sair apaga o token no servidor, e o front volta sozinho para o login quando a API responde 401.
- **CSV seguro:** células que começam com `=`, `+`, `-` ou `@` ganham um `'` na frente, para o Excel não executar fórmulas (CSV injection).
- **Demo que se limpa sozinha:** um Cron Job da Vercel chama `/api/demo/resetar/` uma vez por dia. A rota só existe com o `CRON_SECRET` configurado e confere o segredo com `hmac.compare_digest`.
- **As decisões estão escritas** como [ADRs](docs/adr/README.md): o contexto, o que foi decidido e o preço de cada escolha.
- **Configuração no ambiente:** o mesmo código roda no PC, no CI e na Vercel; só mudam as variáveis de ambiente (banco, `DEBUG`, chave secreta).

## Primeira vez (instalação)

### Back-end
1. `python -m venv .venv` e ative o ambiente
2. `pip install -r requirements.txt`
3. Copie `.env.example` para `.env` e troque a `SECRET_KEY`
4. `docker compose up -d` para ligar o PostgreSQL e o Redis
5. `python manage.py migrate`
6. `python manage.py popular_demo --senha <uma-senha>` para criar usuários e produtos de exemplo

### Front-end
1. `cd frontend`
2. `npm install`

## Dia a dia (ligar o sistema)

Abra o Docker Desktop e use 3 terminais na pasta do projeto:

| Terminal | Comando | O que liga |
|---|---|---|
| 1 | `docker compose up -d` e `python manage.py runserver` | banco, Redis e API (porta 8000) |
| 2 | `celery -A config worker --pool=solo -l info` | o worker que gera os relatórios |
| 3 | `cd frontend` e `npm run dev` | a tela (porta 5173) |

Depois, abra http://localhost:5173.

> O `--pool=solo` é necessário no Windows. Nos terminais 1 e 2, o `(.venv)` precisa estar ativo.

**Tudo no Docker, sem instalar Python nem Node:** `docker compose --profile completo up -d --build` e abra http://localhost:8080 (API, worker do Celery, tela com nginx, banco e Redis). Na primeira vez, crie os usuários com `docker compose exec api python manage.py popular_demo --senha <uma-senha>`.

## Testes
- **Back-end:** `python manage.py test` roda os 91 testes (cobertura de ~98%). Eles não precisam do Redis ligado: a fila é substituída por um mock.
- **Ponta a ponta:** `cd frontend` e `npm run e2e` (Playwright) liga a API e a tela, faz uma venda como Caixa e confere no painel do Dono. Precisa do `popular_demo` com a senha `mercadinho-demo` e roda no CI com um Chrome de verdade.
- **Front-end:** `cd frontend` e `npm test` roda os testes do carrinho, do dinheiro, do `useCarrinho` e do login (Vitest + Testing Library).

A cada push na `main` e em todo pull request, o GitHub Actions roda o Ruff, os testes com um PostgreSQL de verdade e a cobertura (mínimo de 90%), confere se não falta nenhuma migration, faz o `check --deploy` do Django e roda o lint, os testes e o build do front-end. O Dependabot abre PRs semanais com as atualizações das bibliotecas.

**Documentação da API:** `/api/docs/` (Swagger). **Saúde:** `/api/health/` responde se a API e o banco estão no ar.

## Deploy
O `vercel.json` publica os dois lados num projeto só: `/api`, `/admin` e `/static` vão para o Django, e o resto vai para o React. Variáveis no painel da Vercel: `SECRET_KEY`, `DEBUG=False`, `CELERY_TASK_ALWAYS_EAGER=True`, `CSRF_TRUSTED_ORIGINS`, a `DATABASE_URL` criada pela integração com o Neon, `VITE_DEMO=true` (botões de entrar com um clique), `CRON_SECRET` (reset diário da demo), `BLOQUEIO_DEPOIS_DE=0` (sem bloqueio de conta na demo pública) e `PROTEGER_DEMO=True` (as contas de exemplo não podem ter senha, PIN, papel ou status trocados). Opcionais: `SENTRY_DSN` (avisos de erro), `TURNSTILE_SECRET` e `VITE_TURNSTILE_SITEKEY` ("você é um robô?"), as do Mercado Pago (`PAGAMENTO_PROVEDOR`, `MERCADOPAGO_ACCESS_TOKEN`, `MERCADOPAGO_WEBHOOK_SECRET`, `MERCADOPAGO_URL_AVISO`) e as da IA (`ANTHROPIC_API_KEY`, `IA_MODELO`, `IA_LIMITE_DIA`). Todas estão explicadas no `.env.example`.

Depois de cada merge que traz migrations, o workflow **Migrar o banco da demo** roda o `migrate` sozinho. Ele precisa do secret `DEMO_DATABASE_URL` no GitHub (o endereço do Neon sem pooling).

Na primeira vez, o banco da demo é populado do computador, apontando para o banco de produção, com `DEBUG=False` e `PERMITIR_DEMO=True` só naquele terminal (depois, o reset diário cuida disso):

```
python manage.py migrate
python manage.py popular_demo --senha mercadinho-demo --historico
```

## Etapas
- [x] 0. Fundação: projeto, banco no Docker, variáveis de ambiente
- [x] 1. Usuários com papéis (Dono, Caixa, Estoquista)
- [x] 2. Produtos e estoque
- [x] 3. Vendas
- [x] 4. API REST
- [x] 5. Front-end React (tela do caixa)
- [x] 6. Totem de autoatendimento com liberação para maiores de 18
- [x] 7. Painel do dono e relatórios por período com Celery, Redis e CSV
- [x] 8. Testes automatizados no CI e documentação
- [x] Deploy da demo na Vercel
- [x] v1.1: segurança (CSV, limites, sessão), login novo, hook `useCarrinho`, Ruff no CI, reset diário da demo
- [x] v1.5: estoque completo, NF-e, equipe, turno de caixa, testes de ponta a ponta
- [x] v2.0 e v2.1: pagamentos (Pix e cartão simulados) e CPF na nota
- [x] v2.2 e v2.3: produtos por peso (etiqueta da balança) e fiado
- [x] v2.0b: Pix de verdade pelo Mercado Pago (sandbox), com webhook assinado
- [x] v3.0: assistente com IA (tool calling) no painel e "Não achei o código" no totem

## Licença
[MIT](LICENSE) · Mudanças de cada versão no [CHANGELOG](CHANGELOG.md).
