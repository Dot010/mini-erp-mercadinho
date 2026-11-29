import { useState, type FormEvent } from "react";
import { api } from "../api";
import { deTexto, paraApi, paraCentavos, reais } from "../dinheiro";
import type { Turno } from "../tipos";

const hora = (iso: string) =>
  new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

// Tela de abrir o caixa: aparece no lugar das vendas enquanto não houver turno.
export function AbrirCaixa({ aoAbrir }: { aoAbrir: (turno: Turno) => void }) {
  const [fundo, setFundo] = useState("100,00");
  const [erro, setErro] = useState("");

  async function abrir(evento: FormEvent) {
    evento.preventDefault();
    const centavos = deTexto(fundo);
    if (centavos === null) return setErro("Digite o valor do fundo, por exemplo 100,00.");
    try {
      aoAbrir(await api<Turno>("/turno/", { metodo: "POST", corpo: { fundo: paraApi(centavos) } }));
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <form className="abrir-caixa" onSubmit={abrir}>
      <h1>Abrir o caixa</h1>
      <p className="fraco">Conte o dinheiro da gaveta antes de começar: esse é o fundo de troco.</p>
      <label>
        Fundo de troco (R$)
        <input inputMode="decimal" value={fundo} onChange={(e) => setFundo(e.target.value)} />
      </label>
      {erro && <p role="alert" className="alerta">{erro}</p>}
      <button type="submit" className="botao grande">Abrir o caixa</button>
    </form>
  );
}

type Props = { turno: Turno; aoMudar: (turno: Turno | null) => void; aoFechar: (turno: Turno) => void };

// A faixa do turno aberto, com sangria e fechamento.
export function FaixaTurno({ turno, aoMudar, aoFechar }: Props) {
  const [aberto, setAberto] = useState<"sangria" | "fechar" | null>(null);
  const [valor, setValor] = useState("");
  const [motivo, setMotivo] = useState("Cofre");
  const [erro, setErro] = useState("");

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    const centavos = deTexto(valor);
    if (centavos === null) return setErro("Digite um valor, por exemplo 50,00.");
    setErro("");
    try {
      if (aberto === "sangria") {
        aoMudar(
          await api<Turno>("/turno/sangria/", {
            metodo: "POST",
            corpo: { valor: paraApi(centavos), motivo },
          }),
        );
      } else {
        aoFechar(
          await api<Turno>("/turno/fechar/", { metodo: "POST", corpo: { contado: paraApi(centavos) } }),
        );
      }
      setAberto(null);
      setValor("");
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <div className="faixa-turno">
      <span>
        Caixa aberto às <b>{hora(turno.aberto_em)}</b> · na gaveta{" "}
        <b className="mono">R$ {reais(paraCentavos(turno.na_gaveta ?? "0"))}</b>
      </span>
      <div className="acoes">
        <button type="button" className="link" onClick={() => setAberto(aberto === "sangria" ? null : "sangria")}>
          Sangria
        </button>
        <button type="button" className="link" onClick={() => setAberto(aberto === "fechar" ? null : "fechar")}>
          Fechar o caixa
        </button>
      </div>
      {aberto && (
        <form className="faixa-form" onSubmit={enviar}>
          <label>
            {aberto === "sangria" ? "Valor tirado da gaveta (R$)" : "Dinheiro contado na gaveta (R$)"}
            <input autoFocus inputMode="decimal" value={valor} onChange={(e) => setValor(e.target.value)} />
          </label>
          {aberto === "sangria" && (
            <label>
              Motivo
              <input value={motivo} onChange={(e) => setMotivo(e.target.value)} />
            </label>
          )}
          <button type="submit" className="botao">
            {aberto === "sangria" ? "Registrar sangria" : "Fechar e conferir"}
          </button>
          {erro && <p role="alert" className="alerta">{erro}</p>}
        </form>
      )}
    </div>
  );
}

// O resultado do fechamento: esperado × contado.
export function Fechamento({ turno, aoContinuar }: { turno: Turno; aoContinuar: () => void }) {
  const diferenca = paraCentavos(turno.diferenca ?? "0");
  const texto =
    diferenca === 0 ? "Bateu certinho." : diferenca > 0 ? `Sobrou R$ ${reais(diferenca)}.` : `Faltou R$ ${reais(-diferenca)}.`;
  return (
    <section className="abrir-caixa" aria-live="polite">
      <h1>Caixa fechado</h1>
      <dl className="detalhe-dados">
        <div><dt>Esperado na gaveta</dt><dd className="mono">R$ {reais(paraCentavos(turno.esperado ?? "0"))}</dd></div>
        <div><dt>Contado</dt><dd className="mono">R$ {reais(paraCentavos(turno.contado ?? "0"))}</dd></div>
        <div><dt>Vendas no turno</dt><dd className="mono">{turno.vendas}</dd></div>
      </dl>
      <p className={diferenca === 0 ? "ok" : "alerta"}>{texto}</p>
      <button type="button" className="botao" onClick={aoContinuar}>Abrir um novo turno</button>
    </section>
  );
}
