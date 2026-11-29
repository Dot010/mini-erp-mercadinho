import { useState, type FormEvent } from "react";
import { api, guardarToken } from "../api";
import { useAuth } from "../auth/contexto";
import { NOME_PAPEL } from "../tipos";

export function Conta() {
  const { usuario } = useAuth();
  if (!usuario) return null;

  return (
    <main className="pagina">
      <div className="pagina-topo">
        <h1>Minha conta</h1>
      </div>
      <p>
        {usuario.first_name} · {usuario.email} · <span className="fraco">{NOME_PAPEL[usuario.papel]}</span>
      </p>
      <div className="graficos">
        <TrocarSenha />
        <MeuPin />
      </div>
    </main>
  );
}

function TrocarSenha() {
  const [atual, setAtual] = useState("");
  const [nova, setNova] = useState("");
  const [aviso, setAviso] = useState("");
  const [erro, setErro] = useState("");

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    setErro("");
    setAviso("");
    try {
      const { token } = await api<{ token: string }>("/eu/senha/", {
        metodo: "POST",
        corpo: { atual, nova },
      });
      guardarToken(token); // o token antigo foi apagado junto com as outras sessões
      setAtual("");
      setNova("");
      setAviso("Senha trocada. Os outros aparelhos onde você estava logado foram desconectados.");
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <form className="painel-form" onSubmit={enviar} aria-label="Trocar a senha">
      <h2>Trocar a senha</h2>
      <label>
        Senha atual
        <input required type="password" autoComplete="current-password" value={atual} onChange={(e) => setAtual(e.target.value)} />
      </label>
      <label>
        Nova senha
        <input required type="password" autoComplete="new-password" value={nova} onChange={(e) => setNova(e.target.value)} />
      </label>
      <p className="fraco pequeno">Pelo menos 8 caracteres, sem ser só números ou uma senha comum.</p>
      {aviso && <p role="status" className="ok">{aviso}</p>}
      {erro && <p role="alert" className="alerta">{erro}</p>}
      <button type="submit" className="botao">Trocar a senha</button>
    </form>
  );
}

function MeuPin() {
  const [senha, setSenha] = useState("");
  const [pin, setPin] = useState("");
  const [aviso, setAviso] = useState("");
  const [erro, setErro] = useState("");

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    setErro("");
    setAviso("");
    try {
      await api("/eu/pin/", { metodo: "POST", corpo: { senha, pin } });
      setSenha("");
      setPin("");
      setAviso("PIN salvo.");
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <form className="painel-form" onSubmit={enviar} aria-label="Meu PIN">
      <h2>Meu PIN</h2>
      <p className="fraco pequeno">
        De 4 a 6 números. Destrava a tela do caixa e, se você for dono, autoriza descontos.
      </p>
      <label>
        Senha (para confirmar que é você)
        <input required type="password" autoComplete="current-password" value={senha} onChange={(e) => setSenha(e.target.value)} />
      </label>
      <label>
        Novo PIN
        <input
          required
          type="password"
          inputMode="numeric"
          autoComplete="off"
          maxLength={6}
          value={pin}
          onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
        />
      </label>
      {aviso && <p role="status" className="ok">{aviso}</p>}
      {erro && <p role="alert" className="alerta">{erro}</p>}
      <button type="submit" className="botao">Salvar o PIN</button>
    </form>
  );
}
