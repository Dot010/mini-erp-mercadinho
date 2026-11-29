import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth/contexto";
import { deTexto, paraApi, paraCentavos, reais } from "../dinheiro";
import { dataBR } from "../graficos";
import type { Cliente, LinhaExtrato } from "../tipos";

// A caderneta: quem deve, quanto, e o registro de quando paga.
// O caixa consulta e recebe; só o dono cadastra cliente e muda o limite.
export function Fiado() {
  const { usuario } = useAuth();
  const ehDono = usuario?.papel === "dono";
  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [busca, setBusca] = useState("");
  const [aberto, setAberto] = useState<Cliente | null>(null);
  const [novo, setNovo] = useState(false);
  const [erro, setErro] = useState("");

  function carregar() {
    api<Cliente[]>(`/clientes/?busca=${encodeURIComponent(busca)}`)
      .then((lista) => {
        setClientes(lista);
        // Mantém o cliente aberto com os números novos.
        setAberto((atual) => (atual ? (lista.find((c) => c.id === atual.id) ?? atual) : null));
      })
      .catch((e: Error) => setErro(e.message));
  }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(carregar, [busca]);

  const total = clientes.reduce((soma, c) => soma + Math.max(0, paraCentavos(c.deve)), 0);

  return (
    <main className="pagina">
      <div className="pagina-topo">
        <h1>Fiado</h1>
        {ehDono && (
          <button type="button" className="botao" onClick={() => setNovo(true)}>
            + Cliente
          </button>
        )}
      </div>
      {novo && (
        <FormCliente
          aoTerminar={() => {
            setNovo(false);
            carregar();
          }}
          aoCancelar={() => setNovo(false)}
        />
      )}
      {erro && <p role="alert" className="alerta">{erro}</p>}

      <div className="fiado-topo">
        <label className="busca">
          <span className="so-leitor">Buscar cliente</span>
          <input
            placeholder="Buscar pelo nome"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
        </label>
        <p className="mono">
          a receber: <b>R$ {reais(total)}</b>
        </p>
      </div>

      <div className="fiado-layout">
        <div className="rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th>Cliente</th>
                <th className="num">Deve</th>
                <th className="num">Limite</th>
                <th className="num">Pode gastar</th>
              </tr>
            </thead>
            <tbody>
              {clientes.map((c) => (
                <tr
                  key={c.id}
                  className={c.ativo ? (aberto?.id === c.id ? "linha-aberta" : undefined) : "fraco"}
                >
                  <td>
                    <button type="button" className="link forte" onClick={() => setAberto(c)}>
                      {c.nome}
                    </button>
                    {!c.ativo && <span className="categoria">desativado</span>}
                    {c.telefone && <span className="fraco pequeno"> · {c.telefone}</span>}
                  </td>
                  <td className={`num mono forte ${paraCentavos(c.deve) > 0 ? "vermelho" : ""}`}>
                    {reais(paraCentavos(c.deve))}
                  </td>
                  <td className="num mono">{reais(paraCentavos(c.limite))}</td>
                  <td className="num mono">{reais(paraCentavos(c.disponivel))}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {clientes.length === 0 && <p className="fraco vazio">Ninguém na caderneta.</p>}
        </div>

        {aberto && (
          <DetalheCliente
            key={aberto.id}
            cliente={aberto}
            ehDono={ehDono}
            aoMudar={carregar}
            aoFechar={() => setAberto(null)}
          />
        )}
      </div>
    </main>
  );
}

type PropsDetalhe = {
  cliente: Cliente;
  ehDono: boolean;
  aoMudar: () => void;
  aoFechar: () => void;
};

function DetalheCliente({ cliente, ehDono, aoMudar, aoFechar }: PropsDetalhe) {
  const [extrato, setExtrato] = useState<LinhaExtrato[]>([]);
  const [valor, setValor] = useState(reais(paraCentavos(cliente.deve)));
  const [forma, setForma] = useState("dinheiro");
  const [limite, setLimite] = useState(reais(paraCentavos(cliente.limite)));
  const [erro, setErro] = useState("");
  const [aviso, setAviso] = useState("");
  const deve = paraCentavos(cliente.deve);

  useEffect(() => {
    api<LinhaExtrato[]>(`/clientes/${cliente.id}/extrato/`)
      .then(setExtrato)
      .catch(() => setExtrato([]));
  }, [cliente.id, cliente.deve]);

  async function receber(evento: FormEvent) {
    evento.preventDefault();
    setErro("");
    setAviso("");
    const centavos = deTexto(valor);
    if (!centavos) return setErro("Digite quanto o cliente está pagando.");
    try {
      const atualizado = await api<Cliente>(`/clientes/${cliente.id}/receber/`, {
        metodo: "POST",
        corpo: { valor: paraApi(centavos), forma },
      });
      setAviso(`Recebido R$ ${reais(centavos)}. Agora deve R$ ${reais(paraCentavos(atualizado.deve))}.`);
      setValor(reais(paraCentavos(atualizado.deve)));
      aoMudar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  async function mudar(campos: Partial<Cliente>) {
    setErro("");
    try {
      await api(`/clientes/${cliente.id}/`, { metodo: "PATCH", corpo: campos });
      aoMudar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <section className="detalhe-produto" aria-label={`Caderneta de ${cliente.nome}`}>
      <div className="pagina-topo">
        <h2>{cliente.nome}</h2>
        <button type="button" className="link" onClick={aoFechar}>
          Fechar
        </button>
      </div>
      <dl className="detalhe-dados">
        <div>
          <dt>Deve</dt>
          <dd className={`mono ${deve > 0 ? "vermelho" : ""}`}>R$ {reais(deve)}</dd>
        </div>
        <div>
          <dt>Pode gastar</dt>
          <dd className="mono">R$ {reais(paraCentavos(cliente.disponivel))}</dd>
        </div>
        <div>
          <dt>Telefone</dt>
          <dd>{cliente.telefone || "—"}</dd>
        </div>
      </dl>

      {deve > 0 && (
        <form className="receber" onSubmit={receber} aria-label="Receber pagamento">
          <label>
            Recebendo (R$)
            <input inputMode="decimal" value={valor} onChange={(e) => setValor(e.target.value)} />
          </label>
          <label>
            Como
            <select value={forma} onChange={(e) => setForma(e.target.value)}>
              <option value="dinheiro">Dinheiro</option>
              <option value="pix">Pix</option>
              <option value="cartao">Cartão</option>
            </select>
          </label>
          <button type="submit" className="botao">
            Receber
          </button>
        </form>
      )}
      {aviso && <p role="status" className="ok">{aviso}</p>}
      {erro && <p role="alert" className="alerta">{erro}</p>}

      {ehDono && (
        <div className="receber">
          <label>
            Limite (R$)
            <input inputMode="decimal" value={limite} onChange={(e) => setLimite(e.target.value)} />
          </label>
          <button
            type="button"
            className="botao claro"
            onClick={() => {
              const centavos = deTexto(limite);
              if (centavos === null) return setErro("Limite inválido.");
              mudar({ limite: paraApi(centavos) });
            }}
          >
            Mudar limite
          </button>
          <button type="button" className="link" onClick={() => mudar({ ativo: !cliente.ativo })}>
            {cliente.ativo ? "Não vender mais fiado" : "Voltar a vender fiado"}
          </button>
        </div>
      )}

      <h3>Caderneta</h3>
      {extrato.length === 0 ? (
        <p className="fraco">Nenhuma compra fiado ainda.</p>
      ) : (
        <ul className="painel-lista">
          {extrato.map((linha) => (
            <li key={`${linha.tipo}-${linha.id}`}>
              <span>
                {linha.descricao}
                <span className="fraco pequeno"> · {dataBR(linha.quando.slice(0, 10))}</span>
              </span>
              <span className={`mono ${linha.tipo === "compra" ? "vermelho" : "verde"}`}>
                {linha.tipo === "compra" ? "+" : "−"}
                {reais(paraCentavos(linha.valor))}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function FormCliente({ aoTerminar, aoCancelar }: { aoTerminar: () => void; aoCancelar: () => void }) {
  const [nome, setNome] = useState("");
  const [telefone, setTelefone] = useState("");
  const [limite, setLimite] = useState("100,00");
  const [erro, setErro] = useState("");

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    const centavos = deTexto(limite);
    if (centavos === null) return setErro("Limite inválido.");
    try {
      await api("/clientes/", {
        metodo: "POST",
        corpo: { nome, telefone, limite: paraApi(centavos) },
      });
      aoTerminar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <form className="painel-form" onSubmit={enviar} aria-label="Novo cliente">
      <h2>Novo cliente</h2>
      <label>
        Nome
        <input required maxLength={100} value={nome} onChange={(e) => setNome(e.target.value)} />
      </label>
      <label>
        Telefone <span className="fraco pequeno">(opcional)</span>
        <input inputMode="tel" maxLength={20} value={telefone} onChange={(e) => setTelefone(e.target.value)} />
      </label>
      <label>
        Limite do fiado (R$)
        <input inputMode="decimal" value={limite} onChange={(e) => setLimite(e.target.value)} />
      </label>
      {erro && <p role="alert" className="alerta">{erro}</p>}
      <div className="acoes">
        <button type="submit" className="botao">
          Cadastrar
        </button>
        <button type="button" className="link" onClick={aoCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  );
}
