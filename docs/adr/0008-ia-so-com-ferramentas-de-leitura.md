# 0008. A IA só lê, e só pelas ferramentas que escolhemos

**Situação:** aceita

## Contexto
Um assistente em português ajuda o dono ("quanto vendi de cerveja esta semana?") e o cliente do totem ("não achei o código"). Mas a IA pode errar, inventar números ou ser manipulada por um texto malicioso (prompt injection), e cada pergunta custa dinheiro.

## Decisão
- **Tool calling:** a IA não acessa o banco. Ela só pede para rodar funções nossas, todas de leitura. Os números da resposta vêm dessas funções.
- **A tela confere o que a IA devolve:** no totem, os produtos sugeridos são buscados de novo no banco (só ids que existem e estão à venda), e o preço vem do banco.
- **Custo sob controle:** desligado sem `ANTHROPIC_API_KEY`, no máximo `IA_LIMITE_DIA` perguntas por dia, 10 por minuto por pessoa, até 5 voltas por pergunta e um modelo pequeno (`IA_MODELO`).
- **SDK oficial da Anthropic, sem LangChain:** para um ciclo de ferramentas tão pequeno, o SDK direto tem menos dependências (cabe melhor na Vercel) e deixa o mecanismo visível. O conceito é o mesmo do LangChain (`bind_tools` + `ToolMessage`).

## Consequências
- Mesmo convencida por um texto malicioso, a IA não muda preço, não libera produto +18 e não vende nada.
- Preço: uma resposta pode ser imprecisa na redação, então a tela mostra quais ferramentas foram consultadas.
