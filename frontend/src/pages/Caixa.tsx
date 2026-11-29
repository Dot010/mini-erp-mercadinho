import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth/contexto";
import { quantidadeDeItens, subtotal, textoItens, totalEmCentavos } from "../carrinho";
import { Bloqueio } from "../components/Bloqueio";
import { ChamadosTotem } from "../components/ChamadosTotem";
import { Comprovante } from "../components/Comprovante";
import { EscolherCliente } from "../components/EscolherCliente";
import { PainelPagamento } from "../components/PainelPagamento";
import { AbrirCaixa, FaixaTurno, Fechamento } from "../components/TurnoCaixa";
import { deTexto, paraApi, paraCentavos, reais } from "../dinheiro";
import { cpfValido, formatarCpf, soNumeros } from "../documentos";
import { lerCodigo } from "../leitor";
import { porPeso, quantidadeDeTexto, textoQuantidade } from "../quantidade";
import type { Cliente, Cobranca, Pagamento, Produto, Turno, Venda } from "../tipos";
import { useCarrinho } from "../useCarrinho";

const PAGAMENTOS: { valor: Pagamento; texto: string }[] = [
  { valor: "dinheiro", texto: "Dinheiro" },
  { valor: "cartao", texto: "Cartão" },
  { valor: "pix", texto: "Pix" },
  { valor: "fiado", texto: "Fiado" },
];

type Desconto = { centavos: number; pin: string };

export function Caixa() {
  const { usuario } = useAuth();
  const { itens, colocar, tirar, esvaziar } = useCarrinho();
  const [codigo, setCodigo] = useState("");
  const [quantidade, setQuantidade] = useState("1"); // texto: aceita "0,350" (kg)
  const [achados, setAchados] = useState<Produto[]>([]);
  const [pagamento, setPagamento] = useState<Pagamento>("pix");
  const [recebido, setRecebido] = useState("");
  const [desconto, setDesconto] = useState<Desconto | null>(null);
  const [pedindoDesconto, setPedindoDesconto] = useState(false);
  const [erro, setErro] = useState("");
  const [ultima, setUltima] = useState<Venda | null>(null);
  const [cpf, setCpf] = useState<string | null>(null); // null = sem CPF na nota
  const [cobranca, setCobranca] = useState<Cobranca | null>(null);
  const [mostrarComprovante, setMostrarComprovante] = useState(false);
  const [cliente, setCliente] = useState<Cliente | null>(null); // só no fiado
  const [enviando, setEnviando] = useState(false);
  const [turno, setTurno] = useState<Turno | null | undefined>(undefined); // undefined = carregando
  const [fechado, setFechado] = useState<Turno | null>(null);
  const [travado, setTravado] = useState(false);
  const campoCodigo = useRef<HTMLInputElement>(null);
  const finalizarRef = useRef<() => void>(() => {});

  const ehCaixa = usuario?.papel === "caixa";

  useEffect(() => {
    api<Turno | null>("/turno/")
      .then(setTurno)
      .catch(() => setTurno(null));
  }, []);

  // pesado = o peso que veio na etiqueta da balança (aí o campo Qtd não vale).
  function adicionar(produto: Produto, pesado: number | null = null) {
    const qtd = pesado ?? quantidadeDeTexto(quantidade);
    if (qtd === null) throw new Error("Confira a quantidade: use números, como 2 ou 0,350.");
    colocar(produto, qtd);
    setQuantidade("1");
    setAchados([]);
  }

  function escolher(produto: Produto) {
    try {
      adicionar(produto);
    } catch (e) {
      setErro((e as Error).message);
    }
    campoCodigo.current?.focus();
  }

  async function bipar(evento: FormEvent) {
    evento.preventDefault();
    const lido = codigo;
    setCodigo("");
    setErro("");
    setAchados([]);
    try {
      // Só números: é o leitor. Com letras: a Bia está procurando pelo nome.
      if (/^\d+$/.test(lido)) {
        const achado = await lerCodigo(lido);
        if (!achado) throw new Error(`Nenhum produto com o código ${lido}.`);
        adicionar(achado.produto, achado.quantidade);
      } else {
        const lidos = await api<Produto[]>(`/produtos/?busca=${encodeURIComponent(lido)}`);
        const aVenda = lidos.filter((p) => p.ativo).slice(0, 6);
        if (aVenda.length === 0) throw new Error(`Nenhum produto com "${lido}" no nome.`);
        if (aVenda.length === 1) adicionar(aVenda[0]);
        else setAchados(aVenda);
      }
    } catch (e) {
      setErro((e as Error).message);
    }
    campoCodigo.current?.focus();
  }

  const soma = totalEmCentavos(itens);
  const total = Math.max(0, soma - (desconto?.centavos ?? 0));
  const recebidoCentavos = pagamento === "dinheiro" ? deTexto(recebido) : null;
  const troco = recebidoCentavos !== null ? recebidoCentavos - total : null;

  function corpoDaVenda(forma: Pagamento) {
    return {
      pagamento: forma,
      itens: itens.map((item) => ({
        produto: item.produto.codigo_barras,
        quantidade: item.quantidade,
      })),
      ...(desconto && { desconto: paraApi(desconto.centavos), pin_dono: desconto.pin }),
      ...(forma === "dinheiro" && recebidoCentavos !== null && { recebido: paraApi(recebidoCentavos) }),
      ...(cpf && { cpf: soNumeros(cpf) }),
      ...(forma === "fiado" && cliente && { cliente: cliente.id }),
    };
  }

  // A venda fechou (no dinheiro, na hora; no Pix e no cartão, quando o banco aprovou).
  function concluir(venda: Venda) {
    setUltima(venda);
    setCobranca(null);
    esvaziar();
    setDesconto(null);
    setRecebido("");
    setCpf(null);
    setCliente(null);
    // Fiado é exceção: a próxima venda volta para o Pix, para ninguém vender fiado sem querer.
    setPagamento((atual) => (atual === "fiado" ? "pix" : atual));
    api<Turno | null>("/turno/").then(setTurno).catch(() => {}); // atualiza a gaveta
    campoCodigo.current?.focus();
  }

  async function cobrar(forma: Pagamento) {
    setErro("");
    setEnviando(true);
    try {
      if (forma === "dinheiro" || forma === "fiado") {
        concluir(await api<Venda>("/vendas/", { metodo: "POST", corpo: corpoDaVenda(forma) }));
      } else {
        // Pix e cartão: primeiro nasce a cobrança. A venda só vem quando o banco aprovar.
        setPagamento(forma);
        setCobranca(await api<Cobranca>("/pagamentos/", { metodo: "POST", corpo: corpoDaVenda(forma) }));
      }
    } catch (e) {
      setCobranca(null);
      setErro((e as Error).message);
    } finally {
      setEnviando(false);
    }
  }

  async function finalizar() {
    if (itens.length === 0 || enviando || cobranca) return;
    if (troco !== null && troco < 0) return setErro("O valor recebido é menor que o total.");
    if (cpf && !cpfValido(cpf)) return setErro("Confira o CPF: os dígitos não batem.");
    if (pagamento === "fiado") {
      if (!cliente) return setErro("Escolha o cliente do fiado.");
      if (total > paraCentavos(cliente.disponivel)) {
        return setErro(`Passa do limite: ${cliente.nome} só pode mais R$ ${reais(paraCentavos(cliente.disponivel))}.`);
      }
    }
    await cobrar(pagamento);
  }

  // O atalho F9 sempre chama a versão mais nova do finalizar.
  useEffect(() => {
    finalizarRef.current = finalizar;
  });

  useEffect(() => {
    function atalho(evento: KeyboardEvent) {
      if (evento.key === "F2") {
        evento.preventDefault();
        campoCodigo.current?.focus();
      }
      if (evento.key === "F9") {
        evento.preventDefault();
        finalizarRef.current();
      }
    }
    window.addEventListener("keydown", atalho);
    return () => window.removeEventListener("keydown", atalho);
  }, []);

  if (turno === undefined) return <p className="aviso-carregando">Carregando…</p>;
  if (fechado) {
    return (
      <main className="pagina">
        <Fechamento turno={fechado} aoContinuar={() => setFechado(null)} />
      </main>
    );
  }
  // O caixa precisa abrir o turno; o dono pode vender sem.
  if (turno === null && ehCaixa) {
    return (
      <main className="pagina">
        <AbrirCaixa aoAbrir={setTurno} />
      </main>
    );
  }

  return (
    <main className="caixa">
      {travado && <Bloqueio aoDestravar={() => setTravado(false)} />}
      {cobranca && (
        <PainelPagamento
          cobranca={cobranca}
          aoMudar={setCobranca}
          aoPagar={concluir}
          aoRefazer={cobrar}
          aoFechar={() => {
            setCobranca(null);
            campoCodigo.current?.focus();
          }}
        />
      )}
      {mostrarComprovante && ultima && (
        <Comprovante venda={ultima} aoFechar={() => setMostrarComprovante(false)} />
      )}
      <section className="caixa-itens" aria-label="Itens da venda">
        {turno && (
          <FaixaTurno
            turno={turno}
            aoMudar={setTurno}
            aoFechar={(fechou) => {
              setTurno(null);
              setFechado(fechou);
            }}
          />
        )}
        <form className="bipar" onSubmit={bipar}>
          <label className="campo-codigo">
            <span>
              Código de barras ou nome <kbd>[F2]</kbd>
            </span>
            <input
              ref={campoCodigo}
              autoFocus
              required
              value={codigo}
              onChange={(e) => setCodigo(e.target.value.trimStart())}
            />
          </label>
          <label className="campo-qtd">
            Qtd.
            <input
              inputMode="decimal"
              title="Para produto por kg: o peso, ex.: 0,350"
              value={quantidade}
              onChange={(e) => setQuantidade(e.target.value.replace(/[^\d,.]/g, ""))}
            />
          </label>
          <button type="submit" className="botao">
            Adicionar
          </button>
        </form>

        {achados.length > 0 && (
          <div className="achados" role="group" aria-label="Produtos encontrados">
            <span className="fraco pequeno">Qual deles?</span>
            {achados.map((produto) => (
              <button key={produto.id} type="button" className="botao claro" onClick={() => escolher(produto)}>
                {produto.nome} · R$ {reais(paraCentavos(produto.preco))}
              </button>
            ))}
          </div>
        )}

        {erro && <p role="alert" className="alerta">{erro}</p>}

        <div className="rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th>#</th>
                <th>Produto</th>
                <th className="num">Qtd.</th>
                <th className="num">Unit.</th>
                <th className="num">Total</th>
                <th>
                  <span className="so-leitor">Remover</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {itens.map((item, i) => (
                <tr key={item.produto.id}>
                  <td className="mono fraco">{String(i + 1).padStart(3, "0")}</td>
                  <td>
                    {item.produto.nome}{" "}
                    <span className="mono fraco pequeno">{item.produto.codigo_barras}</span>
                  </td>
                  <td className="num mono">{textoQuantidade(item.quantidade, item.produto.unidade)}</td>
                  <td className="num mono">
                    {reais(paraCentavos(item.produto.preco))}
                    {porPeso(item.produto.unidade) && <span className="fraco">/kg</span>}
                  </td>
                  <td className="num mono forte">{reais(subtotal(item))}</td>
                  <td>
                    <button
                      type="button"
                      className="remover"
                      aria-label={`Remover ${item.produto.nome}`}
                      onClick={() => tirar(item.produto.id)}
                    >
                      ×
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {itens.length === 0 && <p className="fraco vazio">Bipe o primeiro produto.</p>}
        </div>
      </section>

      <aside className="caixa-pagamento" aria-label="Pagamento">
        <ChamadosTotem />
        <div className="etiqueta">
          <div className="etiqueta-topo">
            <span>TOTAL</span>
            <span className="mono">{textoItens(quantidadeDeItens(itens))}</span>
          </div>
          <div className="etiqueta-valor mono">
            <span>R$</span>
            {reais(total)}
          </div>
          {desconto && (
            <div className="etiqueta-topo">
              <span>desconto R$ {reais(desconto.centavos)}</span>
              <button type="button" className="link" onClick={() => setDesconto(null)}>
                tirar
              </button>
            </div>
          )}
        </div>

        <fieldset className="pagamentos">
          <legend>Pagamento</legend>
          <div>
            {PAGAMENTOS.map((opcao) => (
              <button
                key={opcao.valor}
                type="button"
                aria-pressed={pagamento === opcao.valor}
                onClick={() => setPagamento(opcao.valor)}
              >
                {opcao.texto}
              </button>
            ))}
          </div>
        </fieldset>

        {pagamento === "fiado" && <EscolherCliente cliente={cliente} aoEscolher={setCliente} />}

        {pagamento === "dinheiro" && (
          <div className="troco">
            <label>
              Recebido (R$)
              <input
                inputMode="decimal"
                placeholder="50,00"
                value={recebido}
                onChange={(e) => setRecebido(e.target.value)}
              />
            </label>
            <p className="mono" aria-live="polite">
              {troco === null ? "Troco: —" : troco < 0 ? `Faltam R$ ${reais(-troco)}` : `Troco: R$ ${reais(troco)}`}
            </p>
          </div>
        )}

        {cpf !== null && (
          <label className="cpf-nota">
            CPF na nota
            <input
              autoFocus
              inputMode="numeric"
              placeholder="000.000.000-00"
              value={cpf}
              onChange={(e) => setCpf(formatarCpf(e.target.value))}
              aria-invalid={cpf.length === 14 && !cpfValido(cpf)}
            />
          </label>
        )}

        {pedindoDesconto && (
          <FormDesconto
            soma={soma}
            aoAplicar={(novo) => {
              setDesconto(novo);
              setPedindoDesconto(false);
            }}
            aoCancelar={() => setPedindoDesconto(false)}
          />
        )}

        <button
          type="button"
          className="botao grande"
          disabled={itens.length === 0 || enviando}
          onClick={finalizar}
        >
          Finalizar venda <kbd>[F9]</kbd>
        </button>
        <div className="acoes">
          <button type="button" className="link" onClick={esvaziar}>
            Limpar a venda
          </button>
          {!desconto && itens.length > 0 && (
            <button type="button" className="link" onClick={() => setPedindoDesconto(true)}>
              Desconto
            </button>
          )}
          {cpf === null && itens.length > 0 && (
            <button type="button" className="link" onClick={() => setCpf("")}>
              CPF na nota
            </button>
          )}
          <button type="button" className="link" onClick={() => setTravado(true)}>
            Travar a tela
          </button>
        </div>

        {ultima && (
          <p role="status" className="mono fraco pequeno ultima">
            última venda: #{ultima.id} · R$ {reais(paraCentavos(ultima.total))} · {ultima.pagamento}
            {ultima.troco && ` · troco R$ ${reais(paraCentavos(ultima.troco))}`}{" "}
            <button type="button" className="link" onClick={() => setMostrarComprovante(true)}>
              comprovante
            </button>
          </p>
        )}
      </aside>
    </main>
  );
}

type PropsDesconto = { soma: number; aoAplicar: (desconto: Desconto) => void; aoCancelar: () => void };

// O desconto só vale com o PIN do dono. A API confere de novo na hora da venda.
function FormDesconto({ soma, aoAplicar, aoCancelar }: PropsDesconto) {
  const [valor, setValor] = useState("");
  const [pin, setPin] = useState("");
  const [erro, setErro] = useState("");

  async function aplicar(evento: FormEvent) {
    evento.preventDefault();
    const centavos = deTexto(valor);
    if (centavos === null || centavos === 0) return setErro("Digite o valor do desconto.");
    if (centavos > soma * 0.3) return setErro("O desconto pode ser de no máximo 30% da compra.");
    try {
      await api("/pin/conferir/", { metodo: "POST", corpo: { pin, de: "dono" } });
      aoAplicar({ centavos, pin });
    } catch (e) {
      setErro((e as Error).message);
      setPin("");
    }
  }

  return (
    <form className="painel-form" onSubmit={aplicar} aria-label="Desconto">
      <h2>Desconto</h2>
      <label>
        Valor (R$)
        <input autoFocus inputMode="decimal" value={valor} onChange={(e) => setValor(e.target.value)} />
      </label>
      <label>
        PIN do dono
        <input
          type="password"
          inputMode="numeric"
          autoComplete="off"
          maxLength={6}
          value={pin}
          onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
        />
      </label>
      {erro && <p role="alert" className="alerta">{erro}</p>}
      <div className="acoes">
        <button type="submit" className="botao">Aplicar</button>
        <button type="button" className="link" onClick={aoCancelar}>Cancelar</button>
      </div>
    </form>
  );
}
