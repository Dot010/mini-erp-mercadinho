import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useAssistenteLigado } from "../assistente";

const EXEMPLOS = [
  "Quanto vendi de cerveja esta semana?",
  "O que precisa repor?",
  "Quem está me devendo mais?",
];

type Resposta = { resposta: string; ferramentas: string[] };

// No painel do dono: perguntas em português sobre vendas, estoque e fiado.
export function Assistente() {
  const ligado = useAssistenteLigado();
  const [pergunta, setPergunta] = useState("");
  const [resposta, setResposta] = useState<Resposta | null>(null);
  const [pensando, setPensando] = useState(false);
  const [erro, setErro] = useState("");

  if (!ligado) return null;

  async function perguntar(texto: string) {
    if (!texto.trim() || pensando) return;
    setPergunta(texto);
    setErro("");
    setResposta(null);
    setPensando(true);
    try {
      setResposta(
        await api<Resposta>("/assistente/perguntar/", { metodo: "POST", corpo: { pergunta: texto } }),
      );
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setPensando(false);
    }
  }

  return (
    <section className="assistente" aria-label="Pergunte ao Balcão">
      <h2>Pergunte ao Balcão</h2>
      <form
        onSubmit={(evento: FormEvent) => {
          evento.preventDefault();
          perguntar(pergunta);
        }}
      >
        <input
          aria-label="Sua pergunta"
          maxLength={300}
          placeholder="Ex.: quanto vendi de café ontem?"
          value={pergunta}
          onChange={(e) => setPergunta(e.target.value)}
        />
        <button type="submit" className="botao" disabled={pensando}>
          {pensando ? "Pensando…" : "Perguntar"}
        </button>
      </form>
      <div className="exemplos">
        {EXEMPLOS.map((exemplo) => (
          <button key={exemplo} type="button" className="link" onClick={() => perguntar(exemplo)}>
            {exemplo}
          </button>
        ))}
      </div>
      {erro && <p role="alert" className="alerta">{erro}</p>}
      {resposta && (
        <div role="status" className="assistente-resposta">
          <p>{resposta.resposta}</p>
          {resposta.ferramentas.length > 0 && (
            <p className="fraco pequeno mono">consultou: {[...new Set(resposta.ferramentas)].join(", ")}</p>
          )}
        </div>
      )}
      <p className="fraco pequeno">
        A IA só lê os números do sistema. Ela não muda preço, estoque nem vendas.
      </p>
    </section>
  );
}
