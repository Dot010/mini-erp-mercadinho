import { useState, type FormEvent } from "react";
import { api } from "../api";
import { paraCentavos, reais } from "../dinheiro";
import type { Produto } from "../tipos";

type Props = { aoEscolher: (produto: Produto) => void; aoFechar: () => void };
type Achados = { mensagem: string; produtos: Produto[] };

// No totem: o produto está sem código? O cliente descreve e a IA procura no catálogo.
// Quem coloca no carrinho é a tela, com o produto e o preço que vieram do banco.
export function NaoAchei({ aoEscolher, aoFechar }: Props) {
  const [texto, setTexto] = useState("");
  const [achados, setAchados] = useState<Achados | null>(null);
  const [procurando, setProcurando] = useState(false);
  const [erro, setErro] = useState("");

  async function procurar(evento: FormEvent) {
    evento.preventDefault();
    if (!texto.trim()) return;
    setErro("");
    setProcurando(true);
    try {
      setAchados(await api<Achados>("/assistente/achar/", { metodo: "POST", corpo: { texto } }));
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setProcurando(false);
    }
  }

  return (
    <div className="pagamento-fundo">
      <section className="pagamento-painel" role="dialog" aria-modal="true" aria-label="Não achei o código">
        <h2>O que você está procurando?</h2>
        <form className="copia-e-cola" onSubmit={procurar}>
          <input
            autoFocus
            aria-label="Descreva o produto"
            maxLength={200}
            placeholder="Ex.: pão de queijo, fruta amarela"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
          />
          <button type="submit" className="botao" disabled={procurando}>
            {procurando ? "Procurando…" : "Procurar"}
          </button>
        </form>
        {erro && <p role="alert" className="alerta">{erro}</p>}
        {achados && (
          <>
            <p aria-live="polite">{achados.mensagem}</p>
            <div className="escolher-cliente" role="group" aria-label="Produtos encontrados">
              {achados.produtos.map((produto) => (
                <button key={produto.id} type="button" className="botao claro" onClick={() => aoEscolher(produto)}>
                  {produto.nome}
                  <span className="fraco pequeno">
                    R$ {reais(paraCentavos(produto.preco))}
                    {produto.unidade === "kg" ? "/kg" : ""}
                    {produto.descricao && ` · ${produto.descricao}`}
                  </span>
                </button>
              ))}
            </div>
          </>
        )}
        <button type="button" className="link" onClick={aoFechar}>
          Voltar
        </button>
      </section>
    </div>
  );
}
