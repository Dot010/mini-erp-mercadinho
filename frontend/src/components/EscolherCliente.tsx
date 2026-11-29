import { useEffect, useState } from "react";
import { api } from "../api";
import { paraCentavos, reais } from "../dinheiro";
import type { Cliente } from "../tipos";

type Props = { cliente: Cliente | null; aoEscolher: (cliente: Cliente | null) => void };

// No fiado, a Bia escolhe quem está levando. A lista já mostra quanto cada um pode gastar.
export function EscolherCliente({ cliente, aoEscolher }: Props) {
  const [busca, setBusca] = useState("");
  const [achados, setAchados] = useState<Cliente[]>([]);

  useEffect(() => {
    if (cliente) return;
    // Espera a pessoa parar de digitar (300 ms) antes de perguntar à API.
    const espera = setTimeout(() => {
      api<Cliente[]>(`/clientes/?busca=${encodeURIComponent(busca)}`)
        .then((lista) => setAchados(lista.filter((c) => c.ativo).slice(0, 5)))
        .catch(() => setAchados([]));
    }, 300);
    return () => clearTimeout(espera);
  }, [busca, cliente]);

  if (cliente) {
    return (
      <div className="cliente-escolhido" aria-live="polite">
        <span>
          Fiado para <b>{cliente.nome}</b>
          <span className="fraco pequeno">
            {" "}· pode gastar R$ {reais(paraCentavos(cliente.disponivel))}
          </span>
        </span>
        <button type="button" className="link" onClick={() => aoEscolher(null)}>
          trocar
        </button>
      </div>
    );
  }

  return (
    <div className="escolher-cliente">
      <label>
        Cliente do fiado
        <input
          autoFocus
          placeholder="Digite o nome"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
      </label>
      <div role="group" aria-label="Clientes">
        {achados.map((c) => (
          <button key={c.id} type="button" className="botao claro" onClick={() => aoEscolher(c)}>
            {c.nome}
            <span className="fraco pequeno">
              deve R$ {reais(paraCentavos(c.deve))} · pode R$ {reais(paraCentavos(c.disponivel))}
            </span>
          </button>
        ))}
        {achados.length === 0 && <span className="fraco pequeno">Ninguém com esse nome.</span>}
      </div>
    </div>
  );
}
