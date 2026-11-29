import { useState, type FormEvent } from "react";
import { api } from "../api";
import { NOME_CATEGORIA, type Categoria, type Produto, type Unidade } from "../tipos";

type Props = { produto?: Produto; aoTerminar: () => void; aoCancelar: () => void };

const UNIDADES: Record<Unidade, string> = { un: "unidade", kg: "quilo", l: "litro", cx: "caixa" };

// Quem digita "8,49" quer dizer 8.49: a API só entende o ponto.
const comPonto = (valor: string) => valor.replace(",", ".");
const comVirgula = (valor?: string) => (valor ?? "").replace(".", ",");

// Um formulário para os dois casos: sem `produto`, cadastra; com `produto`, edita.
export function FormProduto({ produto, aoTerminar, aoCancelar }: Props) {
  const editando = produto !== undefined;
  const [nome, setNome] = useState(produto?.nome ?? "");
  const [codigo, setCodigo] = useState(produto?.codigo_barras ?? "");
  const [preco, setPreco] = useState(comVirgula(produto?.preco));
  const [custo, setCusto] = useState(comVirgula(produto?.custo));
  const [categoria, setCategoria] = useState<Categoria>(produto?.categoria ?? "mercearia");
  const [unidade, setUnidade] = useState<Unidade>(produto?.unidade ?? "un");
  const [descricao, setDescricao] = useState(produto?.descricao ?? "");
  const [validade, setValidade] = useState(produto?.validade ?? "");
  const [minimo, setMinimo] = useState(String(produto?.estoque_minimo ?? 5).replace(".", ","));
  const [balanca, setBalanca] = useState(produto?.codigo_balanca ?? "");
  const [erro, setErro] = useState("");

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    const corpo = {
      nome,
      codigo_barras: codigo,
      preco: comPonto(preco),
      custo: comPonto(custo || "0"),
      categoria,
      unidade,
      descricao,
      validade: validade || null,
      estoque_minimo: comPonto(minimo || "0"),
      codigo_balanca: unidade === "kg" ? balanca : "",
    };
    try {
      if (editando) {
        await api(`/produtos/${produto.id}/`, { metodo: "PATCH", corpo });
      } else {
        await api("/produtos/", { metodo: "POST", corpo });
      }
      aoTerminar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <form
      className="painel-form form-produto"
      onSubmit={enviar}
      aria-label={editando ? `Editar ${produto.nome}` : "Novo produto"}
    >
      <h2>{editando ? `Editar ${produto.nome}` : "Novo produto"}</h2>
      <label>
        Nome
        <input required maxLength={120} value={nome} onChange={(e) => setNome(e.target.value)} />
      </label>
      <label>
        Descrição curta <span className="fraco pequeno">(aparece no totem)</span>
        <input
          maxLength={120}
          placeholder="Pilsen, lata 350 ml"
          value={descricao}
          onChange={(e) => setDescricao(e.target.value)}
        />
      </label>
      <div className="form-linha">
        <label>
          Código de barras
          <input
            required
            inputMode="numeric"
            maxLength={14}
            value={codigo}
            onChange={(e) => setCodigo(e.target.value.trim())}
          />
        </label>
        <label>
          Categoria
          <select value={categoria} onChange={(e) => setCategoria(e.target.value as Categoria)}>
            {(Object.keys(NOME_CATEGORIA) as Categoria[]).map((chave) => (
              <option key={chave} value={chave}>
                {NOME_CATEGORIA[chave]}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="form-linha">
        <label>
          Preço (R$)
          <input
            required
            inputMode="decimal"
            placeholder="8,49"
            value={preco}
            onChange={(e) => setPreco(e.target.value)}
          />
        </label>
        <label>
          Custo (R$)
          <input
            inputMode="decimal"
            placeholder="6,10"
            value={custo}
            onChange={(e) => setCusto(e.target.value)}
          />
        </label>
        <label>
          Vendido por
          <select value={unidade} onChange={(e) => setUnidade(e.target.value as Unidade)}>
            {(Object.keys(UNIDADES) as Unidade[]).map((chave) => (
              <option key={chave} value={chave}>
                {UNIDADES[chave]}
              </option>
            ))}
          </select>
        </label>
      </div>
      {unidade === "kg" && (
        <label>
          Código na balança <span className="fraco pequeno">(5 números, o mesmo cadastrado na balança)</span>
          <input
            inputMode="numeric"
            maxLength={5}
            placeholder="00002"
            value={balanca}
            onChange={(e) => setBalanca(e.target.value.replace(/\D/g, ""))}
          />
        </label>
      )}
      <div className="form-linha">
        <label>
          Validade <span className="fraco pequeno">(lote mais próximo)</span>
          <input type="date" value={validade} onChange={(e) => setValidade(e.target.value)} />
        </label>
        <label>
          Estoque mínimo {unidade === "kg" && <span className="fraco pequeno">(kg)</span>}
          <input
            inputMode="decimal"
            value={minimo}
            onChange={(e) => setMinimo(e.target.value.replace(/[^\d,.]/g, ""))}
          />
        </label>
      </div>
      {!editando && (
        <p className="fraco pequeno">O produto nasce com estoque 0. Depois, lance uma entrada.</p>
      )}
      {erro && <p role="alert" className="alerta">{erro}</p>}
      <div className="acoes">
        <button type="submit" className="botao">
          {editando ? "Salvar" : "Cadastrar"}
        </button>
        <button type="button" className="link" onClick={aoCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  );
}
