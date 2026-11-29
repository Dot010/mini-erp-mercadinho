import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth/contexto";
import { DetalheProduto } from "../components/DetalheProduto";
import { FormEntrada } from "../components/FormEntrada";
import { FormProduto } from "../components/FormProduto";
import { paraCentavos, reais } from "../dinheiro";
import { dataBR, diasAte, margem } from "../graficos";
import { porPeso, textoQuantidade } from "../quantidade";
import { NOME_CATEGORIA, type Produto } from "../tipos";

const acabando = (p: Produto) => p.estoque > 0 && p.estoque <= p.estoque_minimo;
const vencendo = (p: Produto) => p.validade !== null && diasAte(p.validade) <= 7;

const FILTROS = {
  todos: { texto: "Todos", passa: (p: Produto) => p.ativo },
  acabando: { texto: "Acabando", passa: (p: Produto) => p.ativo && acabando(p) },
  sem: { texto: "Sem estoque", passa: (p: Produto) => p.ativo && p.estoque === 0 },
  vencendo: { texto: "Vencendo", passa: (p: Produto) => p.ativo && vencendo(p) },
  inativos: { texto: "Inativos", passa: (p: Produto) => !p.ativo },
};
type Filtro = keyof typeof FILTROS;

// Cada coluna sabe como comparar dois produtos.
const ORDEM = {
  nome: (a: Produto, b: Produto) => a.nome.localeCompare(b.nome, "pt-BR"),
  preco: (a: Produto, b: Produto) => paraCentavos(a.preco) - paraCentavos(b.preco),
  estoque: (a: Produto, b: Produto) => a.estoque - b.estoque,
  validade: (a: Produto, b: Produto) => (a.validade ?? "9999").localeCompare(b.validade ?? "9999"),
};
type Coluna = keyof typeof ORDEM;

type Aberto = { tipo: "entrada" } | { tipo: "novo" } | { tipo: "editar"; produto: Produto } | null;

export function Estoque() {
  const { usuario } = useAuth();
  const [produtos, setProdutos] = useState<Produto[]>([]);
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [busca, setBusca] = useState("");
  const [ordem, setOrdem] = useState<{ coluna: Coluna; subindo: boolean }>({
    coluna: "nome",
    subindo: true,
  });
  const [aberto, setAberto] = useState<Aberto>(null);
  const [detalhe, setDetalhe] = useState<number | null>(null);
  const [erro, setErro] = useState("");

  function carregar() {
    api<Produto[]>("/produtos/")
      .then(setProdutos)
      .catch((e: Error) => setErro(e.message));
  }

  useEffect(carregar, []);

  async function alternarAtivo(produto: Produto) {
    try {
      await api(`/produtos/${produto.id}/`, { metodo: "PATCH", corpo: { ativo: !produto.ativo } });
      carregar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  function pronto() {
    setAberto(null);
    carregar();
  }

  function ordenarPor(coluna: Coluna) {
    setOrdem((atual) => ({
      coluna,
      subindo: atual.coluna === coluna ? !atual.subindo : true,
    }));
  }

  const termo = busca.toLowerCase();
  const visiveis = produtos
    .filter(FILTROS[filtro].passa)
    .filter((p) => p.nome.toLowerCase().includes(termo) || p.codigo_barras.includes(termo))
    .sort((a, b) => ORDEM[ordem.coluna](a, b) * (ordem.subindo ? 1 : -1));
  const ehDono = usuario?.papel === "dono";
  const veCusto = produtos.some((p) => p.custo !== undefined);
  const ativos = produtos.filter((p) => p.ativo);
  const valorEmEstoque = ativos.reduce(
    (soma, p) => soma + Math.round(paraCentavos(p.custo ?? "0") * p.estoque),
    0,
  );
  const selecionado = produtos.find((p) => p.id === detalhe);

  function cabecalho(coluna: Coluna, texto: string, numero = false) {
    const ativa = ordem.coluna === coluna;
    return (
      <th
        className={numero ? "num" : undefined}
        aria-sort={ativa ? (ordem.subindo ? "ascending" : "descending") : "none"}
      >
        <button type="button" className="ordenar" onClick={() => ordenarPor(coluna)}>
          {texto} {ativa ? (ordem.subindo ? "↑" : "↓") : ""}
        </button>
      </th>
    );
  }

  return (
    <main className="pagina">
      <div className="pagina-topo">
        <h1>Estoque</h1>
        <div className="acoes">
          <button type="button" className="botao claro" onClick={() => setAberto({ tipo: "entrada" })}>
            Lançar entrada
          </button>
          <button type="button" className="botao" onClick={() => setAberto({ tipo: "novo" })}>
            + Produto
          </button>
        </div>
      </div>

      <div className="cartoes-estoque">
        <div className="cartao"><span>Produtos à venda</span><strong>{ativos.length}</strong></div>
        <div className={`cartao ${ativos.some(acabando) ? "alerta-leve" : ""}`}>
          <span>Acabando</span><strong>{ativos.filter(acabando).length}</strong>
        </div>
        <div className={`cartao ${ativos.some((p) => p.estoque === 0) ? "alerta-leve" : ""}`}>
          <span>Sem estoque</span><strong>{ativos.filter((p) => p.estoque === 0).length}</strong>
        </div>
        <div className={`cartao ${ativos.some(vencendo) ? "alerta-leve" : ""}`}>
          <span>Vencem em 7 dias</span><strong>{ativos.filter(vencendo).length}</strong>
        </div>
        {veCusto && (
          <div className="cartao">
            <span>Valor em estoque (custo)</span>
            <strong>R$ {reais(valorEmEstoque)}</strong>
          </div>
        )}
      </div>

      {aberto?.tipo === "entrada" && (
        <FormEntrada produtos={produtos} aoTerminar={pronto} aoCancelar={() => setAberto(null)} />
      )}
      {aberto?.tipo === "novo" && <FormProduto aoTerminar={pronto} aoCancelar={() => setAberto(null)} />}
      {aberto?.tipo === "editar" && (
        <FormProduto produto={aberto.produto} aoTerminar={pronto} aoCancelar={() => setAberto(null)} />
      )}
      {erro && <p role="alert" className="alerta">{erro}</p>}

      {selecionado && aberto?.tipo !== "editar" && (
        <DetalheProduto
          produto={selecionado}
          podeEditar={ehDono}
          aoEditar={() => setAberto({ tipo: "editar", produto: selecionado })}
          aoFechar={() => setDetalhe(null)}
        />
      )}

      <div className="filtros">
        <div role="group" aria-label="Filtro">
          {(Object.keys(FILTROS) as Filtro[]).map((chave) => (
            <button
              key={chave}
              type="button"
              aria-pressed={filtro === chave}
              onClick={() => setFiltro(chave)}
            >
              {FILTROS[chave].texto}{" "}
              <span className="mono">{produtos.filter(FILTROS[chave].passa).length}</span>
            </button>
          ))}
        </div>
        <label>
          Buscar
          <input
            type="search"
            placeholder="nome ou código"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
        </label>
      </div>

      <div className="rolagem">
        <table className="tabela">
          <thead>
            <tr>
              {cabecalho("nome", "Produto")}
              <th>Código</th>
              {cabecalho("preco", "Preço", true)}
              {veCusto && <th className="num">Margem</th>}
              {cabecalho("estoque", "Em estoque", true)}
              {cabecalho("validade", "Validade")}
              {ehDono && <th>À venda</th>}
            </tr>
          </thead>
          <tbody>
            {visiveis.map((p) => (
              <tr key={p.id} className={p.estoque === 0 && p.ativo ? "linha-zerada" : undefined}>
                <td>
                  <button type="button" className="nome-produto" onClick={() => setDetalhe(p.id)}>
                    {p.nome}
                  </button>
                  {p.estoque === 0 && p.ativo && <span className="selo">sem estoque</span>}
                  <span className="categoria">{NOME_CATEGORIA[p.categoria]}</span>
                </td>
                <td className="mono fraco">{p.codigo_barras}</td>
                <td className="num">{reais(paraCentavos(p.preco))}</td>
                {veCusto && (
                  <td className="num mono">
                    {p.custo && paraCentavos(p.custo) > 0
                      ? `${margem(paraCentavos(p.preco), paraCentavos(p.custo))}%`
                      : "—"}
                  </td>
                )}
                <td className={`num mono forte ${p.estoque <= p.estoque_minimo ? "vermelho" : ""}`}>
                  {textoQuantidade(p.estoque, p.unidade)}
                  {porPeso(p.unidade) ? "" : ` ${p.unidade}`}
                </td>
                <td className={p.validade && vencendo(p) ? "vermelho" : undefined}>
                  {p.validade ? dataBR(p.validade) : "—"}
                </td>
                {ehDono && (
                  <td>
                    <label className="alternar">
                      <input type="checkbox" checked={p.ativo} onChange={() => alternarAtivo(p)} />
                      <span className="so-leitor">{p.nome} à venda</span>
                    </label>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
        {visiveis.length === 0 && <p className="fraco vazio">Nenhum produto aqui.</p>}
      </div>
      <p className="fraco pequeno">
        Em vermelho: no estoque mínimo ou abaixo, e validade em até 7 dias. Clique no nome para ver o
        detalhe e imprimir a etiqueta. O estoque não se edita aqui; só muda por entrada, saída ou
        venda.
      </p>
    </main>
  );
}
