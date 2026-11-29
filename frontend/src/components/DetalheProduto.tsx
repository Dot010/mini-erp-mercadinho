import { useEffect, useState } from "react";
import { api } from "../api";
import { paraCentavos, reais } from "../dinheiro";
import { dataBR, diasAte, margem } from "../graficos";
import { NOME_CATEGORIA, type Movimentacao, type Produto } from "../tipos";
import { porPeso, textoQuantidade } from "../quantidade";

type Props = { produto: Produto; podeEditar: boolean; aoEditar: () => void; aoFechar: () => void };

export function DetalheProduto({ produto, podeEditar, aoEditar, aoFechar }: Props) {
  const [historico, setHistorico] = useState<Movimentacao[]>([]);

  useEffect(() => {
    api<Movimentacao[]>(`/movimentacoes/?produto=${produto.id}`)
      .then(setHistorico)
      .catch(() => setHistorico([]));
  }, [produto.id]);

  const preco = paraCentavos(produto.preco);
  const custo = produto.custo !== undefined ? paraCentavos(produto.custo) : null;

  return (
    <section className="detalhe-produto" aria-label={`Detalhe de ${produto.nome}`}>
      <div className="pagina-topo">
        <h2>{produto.nome}</h2>
        <div className="acoes">
          {podeEditar && (
            <button type="button" className="botao claro" onClick={aoEditar}>
              Editar
            </button>
          )}
          <button type="button" className="botao claro" onClick={() => window.print()}>
            Imprimir etiqueta
          </button>
          <button type="button" className="link" onClick={aoFechar}>
            Fechar
          </button>
        </div>
      </div>

      <dl className="detalhe-dados">
        <div><dt>Categoria</dt><dd>{NOME_CATEGORIA[produto.categoria]}</dd></div>
        <div><dt>Descrição</dt><dd>{produto.descricao || "—"}</dd></div>
        <div><dt>Preço</dt><dd className="mono">R$ {reais(preco)}</dd></div>
        {custo !== null && (
          <div>
            <dt>Custo e margem</dt>
            <dd className="mono">R$ {reais(custo)} · {margem(preco, custo)}%</dd>
          </div>
        )}
        <div>
          <dt>Estoque</dt>
          <dd className="mono">
            {textoQuantidade(produto.estoque, produto.unidade)}
            {porPeso(produto.unidade) ? "" : ` ${produto.unidade}`} (mínimo{" "}
            {textoQuantidade(produto.estoque_minimo, produto.unidade)})
            {produto.codigo_balanca && ` · balança ${produto.codigo_balanca}`}
          </dd>
        </div>
        <div>
          <dt>Validade</dt>
          <dd>
            {produto.validade
              ? `${dataBR(produto.validade)} (${textoValidade(diasAte(produto.validade))})`
              : "—"}
          </dd>
        </div>
      </dl>

      <h3>Últimas movimentações</h3>
      {historico.length === 0 ? (
        <p className="fraco">Nenhuma ainda.</p>
      ) : (
        <ul className="painel-lista">
          {historico.slice(0, 8).map((m) => (
            <li key={m.id}>
              <span>
                {m.tipo === "entrada" ? "Entrada" : "Saída"} · {m.motivo || "sem motivo"}
                <span className="fraco pequeno"> · {m.usuario_nome}, {dataBR(m.criado_em.slice(0, 10))}</span>
              </span>
              <span className={`mono ${m.tipo === "saida" ? "vermelho" : ""}`}>
                {m.tipo === "entrada" ? "+" : "−"}
                {textoQuantidade(m.quantidade, produto.unidade)}
              </span>
            </li>
          ))}
        </ul>
      )}

      {/* A etiqueta de gôndola: aparece aqui como prévia e é a única coisa impressa. */}
      <div className="etiqueta-gondola" aria-hidden="true">
        <span className="gondola-nome">{produto.nome}</span>
        <span className="gondola-descricao">{produto.descricao}</span>
        <span className="gondola-preco mono">
          <small>R$</small>
          {reais(preco)}
          <small>/{produto.unidade}</small>
        </span>
        <span className="gondola-codigo mono">{produto.codigo_barras}</span>
      </div>
    </section>
  );
}

function textoValidade(dias: number) {
  if (dias < 0) return "vencido";
  if (dias === 0) return "vence hoje";
  return `faltam ${dias} ${dias === 1 ? "dia" : "dias"}`;
}
