import { useEffect, useState, type FormEvent } from "react";
import { api, baixarArquivo } from "../api";
import { Colunas } from "../components/Colunas";
import { Rosca } from "../components/Rosca";
import { paraCentavos, reais } from "../dinheiro";
import { COR_PAGAMENTO, dataBR } from "../graficos";
import { NOME_PAGAMENTO, type Relatorio, type Resumo } from "../tipos";
import { textoQuantidade } from "../quantidade";

const NOME_STATUS: Record<Relatorio["status"], string> = {
  pendente: "Gerando…",
  pronto: "Pronto",
  erro: "Erro",
};

function hojeISO() {
  return new Date().toLocaleDateString("en-CA");
}

function inicioDoMesISO() {
  return hojeISO().slice(0, 8) + "01";
}

export function Relatorios() {
  const [lista, setLista] = useState<Relatorio[]>([]);
  const [inicio, setInicio] = useState(inicioDoMesISO);
  const [fim, setFim] = useState(hojeISO);
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [aberto, setAberto] = useState<number | null>(null);

  function carregar() {
    api<Relatorio[]>("/relatorios/")
      .then(setLista)
      .catch((e: Error) => setErro(e.message));
  }

  useEffect(carregar, []);

  const temPendente = lista.some((r) => r.status === "pendente");

  useEffect(() => {
    if (!temPendente) return;
    const relogio = setInterval(carregar, 2000);
    return () => clearInterval(relogio);
  }, [temPendente]);

  async function pedir(evento: FormEvent) {
    evento.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      await api("/relatorios/", { metodo: "POST", corpo: { inicio, fim } });
      carregar();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setEnviando(false);
    }
  }

  async function baixar(relatorio: Relatorio) {
    try {
      await baixarArquivo(
        `/relatorios/${relatorio.id}/csv/`,
        `relatorio_${relatorio.inicio}_${relatorio.fim}.csv`,
      );
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <main className="pagina">
      <div className="pagina-topo">
        <h1>Relatórios</h1>
      </div>

      <form className="relatorio-form" onSubmit={pedir}>
        <label>
          De
          <input
            type="date"
            value={inicio}
            onChange={(e) => setInicio(e.target.value)}
            required
          />
        </label>
        <label>
          Até
          <input
            type="date"
            value={fim}
            onChange={(e) => setFim(e.target.value)}
            required
          />
        </label>
        <button type="submit" className="botao" disabled={enviando}>
          {enviando ? "Pedindo…" : "Gerar relatório"}
        </button>
      </form>

      {erro && (
        <p role="alert" className="alerta">
          {erro}
        </p>
      )}

      {lista.length === 0 ? (
        <p className="vazio fraco">Nenhum relatório pedido ainda.</p>
      ) : (
        <div className="rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th>Período</th>
                <th>Status</th>
                <th className="num">Total</th>
                <th className="num">Vendas</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {lista.map((relatorio) => (
                <tr key={relatorio.id}>
                  <td>
                    {dataBR(relatorio.inicio)} a {dataBR(relatorio.fim)}
                  </td>
                  <td>{NOME_STATUS[relatorio.status]}</td>
                  <td className="num mono">
                    {relatorio.dados
                      ? `R$ ${reais(paraCentavos(relatorio.dados.total))}`
                      : "—"}
                  </td>
                  <td className="num mono">
                    {relatorio.dados ? relatorio.dados.vendas : "—"}
                  </td>
                  <td className="num">
                    {relatorio.status === "pronto" && (
                      <div className="acoes acoes-direita">
                        <button
                          type="button"
                          className="botao claro"
                          aria-expanded={aberto === relatorio.id}
                          onClick={() => setAberto(aberto === relatorio.id ? null : relatorio.id)}
                        >
                          {aberto === relatorio.id ? "Fechar" : "Ver"}
                        </button>
                        <button
                          type="button"
                          className="botao claro"
                          onClick={() => baixar(relatorio)}
                        >
                          Baixar CSV
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {lista.map(
        (relatorio) =>
          relatorio.id === aberto &&
          relatorio.dados && (
            <DetalheRelatorio
              key={relatorio.id}
              periodo={`${dataBR(relatorio.inicio)} a ${dataBR(relatorio.fim)}`}
              dados={relatorio.dados}
            />
          ),
      )}
    </main>
  );
}

function DetalheRelatorio({ periodo, dados }: { periodo: string; dados: Resumo }) {
  const pagamentos = dados.por_pagamento.map((linha) => ({
    rotulo: `${NOME_PAGAMENTO[linha.pagamento]} (${linha.vendas})`,
    valor: paraCentavos(linha.total),
    cor: COR_PAGAMENTO[linha.pagamento],
    detalhe: `R$ ${reais(paraCentavos(linha.total))}`,
  }));

  return (
    <section className="detalhe-relatorio" aria-label={`Relatório de ${periodo}`}>
      <h2>{periodo}</h2>
      <div className="cartoes-estoque">
        <div className="cartao"><span>Total vendido</span><strong>R$ {reais(paraCentavos(dados.total))}</strong></div>
        <div className="cartao"><span>Vendas</span><strong>{dados.vendas}</strong></div>
        <div className="cartao"><span>Ticket médio</span><strong>R$ {reais(paraCentavos(dados.ticket_medio))}</strong></div>
        {/* Relatórios antigos não têm lucro: só aparece se existir. */}
        {dados.lucro !== undefined && (
          <div className="cartao">
            <span>Lucro bruto ({dados.margem ?? 0}%)</span>
            <strong>R$ {reais(paraCentavos(dados.lucro))}</strong>
          </div>
        )}
        {dados.movimento && (
          <div className="cartao">
            <span title="Unidades e quilos somados">Entradas × saídas (un. + kg)</span>
            <strong>
              {textoQuantidade(dados.movimento.entradas, "un")} ×{" "}
              {textoQuantidade(dados.movimento.saidas, "un")}
            </strong>
          </div>
        )}
      </div>
      <div className="graficos">
        {dados.por_dia && <Colunas dias={dados.por_dia} />}
        <Rosca
          titulo="Por pagamento"
          fatias={pagamentos}
          centro={String(dados.vendas)}
          legendaCentro={dados.vendas === 1 ? "venda" : "vendas"}
        />
      </div>
    </section>
  );
}
