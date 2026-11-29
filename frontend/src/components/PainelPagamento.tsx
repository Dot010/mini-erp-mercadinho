import QRCode from "qrcode";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { paraCentavos, reais } from "../dinheiro";
import type { Cobranca, Venda } from "../tipos";

type Props = {
  cobranca: Cobranca;
  aoMudar: (cobranca: Cobranca) => void;
  aoPagar: (venda: Venda) => void;
  aoRefazer: (forma: Cobranca["forma"]) => void;
  aoFechar: () => void;
};

function relogio(milissegundos: number) {
  const segundos = Math.max(0, Math.ceil(milissegundos / 1000));
  return `${Math.floor(segundos / 60)}:${String(segundos % 60).padStart(2, "0")}`;
}

// A tela do Pix e da maquininha. Ela pergunta à API a cada 2 segundos: "já pagou?"
// (isso se chama polling). Quando a resposta é "aprovado", a venda já existe.
export function PainelPagamento({ cobranca, aoMudar, aoPagar, aoRefazer, aoFechar }: Props) {
  const [qr, setQr] = useState("");
  const [agora, setAgora] = useState(() => Date.now());
  const [erro, setErro] = useState("");
  const [copiado, setCopiado] = useState(false);
  const pendente = cobranca.status === "pendente";

  function receber(nova: Cobranca) {
    if (nova.status === "aprovado" && nova.venda) aoPagar(nova.venda);
    else aoMudar(nova);
  }
  // O relógio do polling sempre chama a versão mais nova do receber (igual ao F9 do caixa).
  const receberRef = useRef(receber);
  useEffect(() => {
    receberRef.current = receber;
  });

  useEffect(() => {
    if (!cobranca.qr_code) return;
    QRCode.toDataURL(cobranca.qr_code, { margin: 1, width: 240 })
      .then(setQr)
      .catch(() => setQr(""));
  }, [cobranca.qr_code]);

  useEffect(() => {
    if (!pendente) return;
    const pergunta = setInterval(() => {
      api<Cobranca>(`/pagamentos/${cobranca.id}/`)
        .then((nova) => receberRef.current(nova))
        .catch(() => {});
    }, 2000);
    const ponteiro = setInterval(() => setAgora(Date.now()), 1000);
    return () => {
      clearInterval(pergunta);
      clearInterval(ponteiro);
    };
  }, [cobranca.id, pendente]);

  async function simular(resultado: "aprovado" | "recusado") {
    setErro("");
    try {
      receber(
        await api<Cobranca>(`/pagamentos/${cobranca.id}/simular/`, {
          metodo: "POST",
          corpo: { resultado },
        }),
      );
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  async function cancelar() {
    if (pendente) {
      await api(`/pagamentos/${cobranca.id}/cancelar/`, { metodo: "POST" }).catch(() => {});
    }
    aoFechar();
  }

  async function copiar() {
    try {
      await navigator.clipboard.writeText(cobranca.qr_code);
      setCopiado(true);
    } catch {
      setCopiado(false);
    }
  }

  const ehPix = cobranca.forma === "pix";
  const restante = new Date(cobranca.expira_em).getTime() - agora;

  return (
    <div className="pagamento-fundo">
      <section className="pagamento-painel" role="dialog" aria-modal="true" aria-label="Pagamento">
        <header>
          <span className="fraco">{ehPix ? "Pix" : "Cartão"}</span>
          <span className="pagamento-valor mono">R$ {reais(paraCentavos(cobranca.valor))}</span>
        </header>

        {pendente && ehPix && (
          <>
            {qr ? (
              <img className="pagamento-qr" src={qr} alt="QR Code do Pix" />
            ) : (
              <div className="pagamento-qr" aria-hidden="true" />
            )}
            <p>Abra o app do banco, escolha Pix e aponte a câmera para o QR.</p>
            <div className="copia-e-cola">
              <input readOnly aria-label="Pix copia e cola" value={cobranca.qr_code} />
              <button type="button" className="botao claro" onClick={copiar}>
                {copiado ? "Copiado" : "Copiar"}
              </button>
            </div>
          </>
        )}
        {pendente && !ehPix && (
          <p className="pagamento-maquininha">
            Aproxime, insira ou passe o cartão na maquininha.
          </p>
        )}
        {pendente && (
          <p className="mono fraco" aria-live="off">
            esperando o banco · vence em {relogio(restante)}
          </p>
        )}

        {cobranca.status === "recusado" && (
          <>
            <p role="alert" className="alerta">
              {cobranca.motivo || "Pagamento recusado."}
            </p>
            <div className="acoes">
              <button type="button" className="botao" onClick={() => aoRefazer(cobranca.forma)}>
                Tentar de novo
              </button>
              {!ehPix && (
                <button type="button" className="botao claro" onClick={() => aoRefazer("pix")}>
                  Pagar com Pix
                </button>
              )}
            </div>
          </>
        )}
        {cobranca.status === "expirado" && (
          <>
            <p role="alert" className="alerta">
              {ehPix ? "O QR venceu sem pagamento." : "A maquininha cansou de esperar."}
            </p>
            <button type="button" className="botao" onClick={() => aoRefazer(cobranca.forma)}>
              Gerar outro
            </button>
          </>
        )}

        {erro && <p role="alert" className="alerta">{erro}</p>}

        {pendente && cobranca.simulado && (
          <div className="simulador" role="group" aria-label="Simular o banco">
            <span className="fraco pequeno">Demo: faça o papel do banco</span>
            <button type="button" className="link" onClick={() => simular("aprovado")}>
              Simular aprovado
            </button>
            <button type="button" className="link" onClick={() => simular("recusado")}>
              Simular recusado
            </button>
          </div>
        )}

        <button type="button" className="link" onClick={cancelar}>
          {pendente ? "Cancelar pagamento" : "Voltar"}
        </button>
      </section>
    </div>
  );
}
