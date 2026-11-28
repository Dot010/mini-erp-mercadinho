import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router";
import { ErroApi } from "../api";
import { INICIO, useAuth } from "../auth/contexto";

export function Login() {
  const { usuario, entrar } = useAuth();
  const navegar = useNavigate();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [verSenha, setVerSenha] = useState(false);
  const [espera, setEspera] = useState(0);

  useEffect(() => {
    if (espera <= 0) return;
    const relogio = setTimeout(() => setEspera(espera - 1), 1000);
    return () => clearTimeout(relogio);
  }, [espera]);

  if (usuario) return <Navigate to={INICIO[usuario.papel]} replace />;

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      const quem = await entrar(email, senha);
      navegar(INICIO[quem.papel], { replace: true });
    } catch (e) {
      if (e instanceof ErroApi && e.status === 429 && e.espera > 0) {
        setEspera(e.espera);
      } else {
        setErro(e instanceof Error ? e.message : "Não deu para entrar.");
      }
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main className="login">
      <form onSubmit={enviar}>
        <div className="login-topo">
          <img src="/favicon.svg" alt="" width={40} height={40} />
          <div>
            <span className="marca">Balcão</span>
            <p className="fraco pequeno">Gestão para mercadinhos de bairro</p>
          </div>
        </div>
        <p className="fraco pequeno">
          Loja: <span className="forte">Mercado Boa Vista</span>
        </p>
        <label>
          E-mail
          <input
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label>
          Senha
          <span className="campo-senha">
            <input
              type={verSenha ? "text" : "password"}
              autoComplete="current-password"
              required
              value={senha}
              onChange={(e) => setSenha(e.target.value)}
            />
            <button
              type="button"
              className="ver-senha"
              aria-label={verSenha ? "Esconder senha" : "Mostrar senha"}
              onClick={() => setVerSenha(!verSenha)}
            >
              {verSenha ? "🙈" : "👁"}
            </button>
          </span>
        </label>
        {espera > 0 && (
          <p role="alert" className="alerta">
            Muitas tentativas. Tente de novo em {espera} s.
          </p>
        )}
        {erro && (
          <p role="alert" className="alerta">
            {erro}
          </p>
        )}
        <button type="submit" className="botao" disabled={enviando || espera > 0}>
          {enviando ? "Entrando…" : "Entrar"}
        </button>
        <p className="fraco pequeno">
          Esqueceu a senha? Fale com o dono do mercado.
        </p>
      </form>
    </main>
  );
}