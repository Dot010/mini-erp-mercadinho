import { useEffect, useState } from "react";
import { Link } from "react-router";
import { api } from "../api";
import { paraCentavos, reais } from "../dinheiro";
import { Assistente } from "../components/Assistente";
import { Rosca } from "../components/Rosca";
import { COR_PAGAMENTO, comparacao, dataBR } from "../graficos";
import { textoQuantidade } from "../quantidade";
import { NOME_PAGAMENTO, type Painel as DadosPainel } from "../tipos";

const A_CADA_30_SEGUNDOS = 30000;

export function Painel() {
  const [dados, setDados] = useState<DadosPainel | null>(null);
  const [erro, setErro] = useState("");

  useEffect(() => {
    function buscar() {
      api<DadosPainel>("/painel/")
        .then((novos) => {
          setDados(novos);
          setErro("");
        })
        .catch((e: Error) => setErro(e.message));
    }
    buscar();
    const relogio = setInterval(buscar, A_CADA_30_SEGUNDOS);
    return () => clearInterval(relogio);
  }, []);

  if (!dados) {
    return (
      <main className="pagina">
        {erro ? <p role="alert" className="alerta">{erro}</p> : <p className="fraco">Carregando…</p>}
      </main>
    );
  }
  const maiorQuantidade = Math.max(...dados.mais_vendidos.map((item) => item.quantidade), 1);
  const totalCentavos = paraCentavos(dados.total);
  const pagamentos = dados.por_pagamento.map((linha) => ({
    rotulo: `${NOME_PAGAMENTO[linha.pagamento]} (${linha.vendas})`,
    valor: paraCentavos(linha.total),
    cor: COR_PAGAMENTO[linha.pagamento],
    detalhe: `R$ ${reais(paraCentavos(linha.total))}`,
  }));
  const { ok, acabando, sem } = dados.situacao;
  const estoque = [
    { rotulo: "Em dia", valor: ok, cor: "var(--verde)" },
    { rotulo: "Acabando", valor: acabando, cor: "var(--etiqueta)" },
    { rotulo: "Sem estoque", valor: sem, cor: "var(--vermelho)" },
  ];

  return (
    <main className="pagina painel">
      <div className="pagina-topo">
        <h1>Painel de hoje</h1>
        {erro && <p role="alert" className="alerta">Sem conexão. Mostrando os últimos números.</p>}
      </div>

      <div className="painel-cartoes">
        <section className="etiqueta">
          <div className="etiqueta-topo"><span>VENDIDO HOJE</span></div>
          <div className="etiqueta-valor mono">R$ {reais(totalCentavos)}</div>
          <span className="etiqueta-rodape">{comparacao(totalCentavos, paraCentavos(dados.ontem))}</span>
        </section>
        <section className="etiqueta">
          <div className="etiqueta-topo"><span>VENDAS</span></div>
          <div className="etiqueta-valor mono">{dados.vendas}</div>
          <span className="etiqueta-rodape">
            ticket médio R$ {reais(paraCentavos(dados.ticket_medio))}
          </span>
        </section>
        <section className="etiqueta">
          <div className="etiqueta-topo"><span>LUCRO BRUTO</span></div>
          <div className="etiqueta-valor mono">R$ {reais(paraCentavos(dados.lucro ?? "0"))}</div>
          <span className="etiqueta-rodape">margem de {dados.margem ?? 0}%</span>
        </section>
        <section className="etiqueta">
          <div className="etiqueta-topo"><span>FIADO A RECEBER</span></div>
          <div className="etiqueta-valor mono">
            R$ {reais(paraCentavos(dados.fiado_a_receber ?? "0"))}
          </div>
          <Link className="etiqueta-rodape" to="/fiado">ver a caderneta</Link>
        </section>
      </div>

      <Assistente />

      <div className="graficos">
        <section>
          <h2>Mais vendidos</h2>
          {dados.mais_vendidos.length === 0 ? (
            <p className="vazio">Nenhuma venda ainda hoje.</p>
          ) : (
            <ul className="barras">
              {dados.mais_vendidos.map((item) => (
                <li key={item.nome}>
                  <span>{item.nome}</span>
                  <span className="barras-trilho">
                    <span
                      className="barras-cheia"
                      style={{ width: `${(item.quantidade / maiorQuantidade) * 100}%` }}
                    />
                  </span>
                  <span className="mono num">
                    {item.unidade === "kg"
                      ? textoQuantidade(item.quantidade, "kg")
                      : `${item.quantidade} un.`}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <Rosca
          titulo="Por pagamento"
          fatias={pagamentos}
          centro={String(dados.vendas)}
          legendaCentro={dados.vendas === 1 ? "venda" : "vendas"}
        />
        <Rosca
          titulo="Situação do estoque"
          fatias={estoque}
          centro={String(ok + acabando + sem)}
          legendaCentro="produtos"
        />
      </div>

      <div className="graficos">
        <section>
          <h2>Precisa repor</h2>
          {dados.repor.length === 0 ? (
            <p className="vazio fraco">Tudo acima do estoque mínimo.</p>
          ) : (
            <ul className="painel-lista">
              {dados.repor.map((item) => (
                <li key={item.nome}>
                  <span>{item.nome}</span>
                  <span className={`mono ${item.estoque === 0 ? "vermelho" : ""}`}>
                    {textoQuantidade(item.estoque, item.unidade ?? "un")} de{" "}
                    {textoQuantidade(item.estoque_minimo, item.unidade ?? "un")}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section>
          <h2>Vence em até 7 dias</h2>
          {dados.vencendo.length === 0 ? (
            <p className="vazio fraco">Nada vencendo esta semana.</p>
          ) : (
            <ul className="painel-lista">
              {dados.vencendo.map((item) => (
                <li key={item.nome}>
                  <span>{item.nome}</span>
                  <span className={`mono ${item.vencido ? "vermelho" : ""}`}>
                    {item.vencido ? "vencido em " : ""}
                    {dataBR(item.validade)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </main>
  );
}
