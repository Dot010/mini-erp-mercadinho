import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth/contexto";

// A tela travada: a Bia sai rapidinho e ninguém mexe no caixa dela.
// Destrava com o PIN dela, sem precisar deslogar (o token continua valendo).
export function Bloqueio({ aoDestravar }: { aoDestravar: () => void }) {
  const { usuario } = useAuth();
  const [pin, setPin] = useState("");
  const [erro, setErro] = useState("");

  async function destravar(evento: FormEvent) {
    evento.preventDefault();
    try {
      await api("/pin/conferir/", { metodo: "POST", corpo: { pin, de: "eu" } });
      aoDestravar();
    } catch (e) {
      setErro((e as Error).message);
      setPin("");
    }
  }

  return (
    <div className="bloqueio" role="dialog" aria-modal="true" aria-labelledby="titulo-bloqueio">
      <form onSubmit={destravar}>
        <h1 id="titulo-bloqueio">Caixa travado</h1>
        <p className="fraco">{usuario?.first_name}, digite o seu PIN para voltar.</p>
        <label>
          PIN
          <input
            autoFocus
            type="password"
            inputMode="numeric"
            autoComplete="off"
            maxLength={6}
            value={pin}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
          />
        </label>
        {erro && <p role="alert" className="alerta">{erro}</p>}
        <button type="submit" className="botao grande">Destravar</button>
      </form>
    </div>
  );
}
