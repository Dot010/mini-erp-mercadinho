import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router";
import { ErroApi } from "../api";
import { INICIO, useAuth } from "../auth/contexto";
import { CHAVE_TURNSTILE, Captcha } from "../components/Captcha";

// Só na demo online (VITE_DEMO=true na Vercel): entrar com um clique.
// A senha já é pública no README, então não há segredo aqui.
const DEMO = import.meta.env.VITE_DEMO === "true";
const SENHA_DEMO = "mercadinho-demo";
const CONTAS_DEMO = [
  { papel: "Dono", email: "dono@mercadinho.com" },
  { papel: "Caixa", email: "bia@mercadinho.com" },
  { papel: "Estoquista", email: "carlos@mercadinho.com" },
  { papel: "Totem", email: "totem@mercadinho.com" },
];

export function Login() {
  const { usuario, entrar } = useAuth();
  const navegar = useNavigate();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [verSenha, setVerSenha] = useState(false);
  const [espera, setEspera] = useState(0);
  const [precisaCaptcha, setPrecisaCaptcha] = useState(false);
  const [captcha, setCaptcha] = useState("");
  // Cada resposta do Turnstile vale uma vez: trocar a "key" desenha um desafio novo.
  const [rodadaCaptcha, setRodadaCaptcha] = useState(0);
  const guardarCaptcha = useCallback((token: string) => setCaptcha(token), []);

  useEffect(() => {
    if (espera <= 0) return;
    const relogio = setTimeout(() => setEspera(espera - 1), 1000);
    return () => clearTimeout(relogio);
  }, [espera]);

  if (usuario) return <Navigate to={INICIO[usuario.papel]} replace />;

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    await entrarCom(email, senha);
  }

  async function entrarCom(emailUsado: string, senhaUsada: string) {
    setErro("");
    setEnviando(true);
    try {
      const quem = await entrar(emailUsado, senhaUsada, captcha);
      navegar(INICIO[quem.papel], { replace: true });
    } catch (e) {
      if (e instanceof ErroApi && CHAVE_TURNSTILE && pedeCaptcha(e.corpo)) {
        setPrecisaCaptcha(true);
        setCaptcha("");
        setRodadaCaptcha((rodada) => rodada + 1);
      }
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
              // O botão do olho está dentro do mesmo <label>; sem isto, o leitor de
              // tela anunciaria o campo como "Senha Mostrar senha".
              aria-label="Senha"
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
        {precisaCaptcha && <Captcha key={rodadaCaptcha} aoResolver={guardarCaptcha} />}
        <button
          type="submit"
          className="botao"
          disabled={enviando || espera > 0 || (precisaCaptcha && !captcha)}
        >
          {enviando ? "Entrando…" : "Entrar"}
        </button>
        <p className="fraco pequeno">
          Esqueceu a senha? Fale com o dono do mercado.
        </p>
        {DEMO && (
          <div className="demo-contas">
            <p className="fraco pequeno">Demonstração: entre com um clique como</p>
            <div>
              {CONTAS_DEMO.map((conta) => (
                <button
                  key={conta.email}
                  type="button"
                  className="botao claro"
                  disabled={enviando || espera > 0}
                  onClick={() => entrarCom(conta.email, SENHA_DEMO)}
                >
                  {conta.papel}
                </button>
              ))}
            </div>
          </div>
        )}
      </form>
    </main>
  );
}

function pedeCaptcha(corpo: unknown) {
  return typeof corpo === "object" && corpo !== null && "captcha" in corpo && corpo.captcha === true;
}
