import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth/contexto";
import {
  produtoEmDestaque,
  quantidadeDeItens,
  subtotal,
  textoItens,
  totalEmCentavos,
  type Item,
} from "../carrinho";
import { useAssistenteLigado } from "../assistente";
import { NaoAchei } from "../components/NaoAchei";
import { PainelPagamento } from "../components/PainelPagamento";
import { paraCentavos, reais } from "../dinheiro";
import { cpfValido, formatarCpf, soNumeros } from "../documentos";
import { lerCodigo } from "../leitor";
import { porPeso, textoQuantidade } from "../quantidade";
import type { Chamado, Cobranca, Produto, Venda } from "../tipos";
import { useCarrinho } from "../useCarrinho";

export function Totem() {
  const { sair } = useAuth();
  const { itens, colocar, tirar, esvaziar } = useCarrinho();
  const [codigo, setCodigo] = useState("");
  const [ultimo, setUltimo] = useState<Produto | null>(null);
  const [erro, setErro] = useState("");
  const campo = useRef<HTMLInputElement>(null);
  const [chamado, setChamado] = useState<Chamado | null>(null);
  const [pago, setPago] = useState<Venda | null>(null);
  const [cobranca, setCobranca] = useState<Cobranca | null>(null);
  const [cpf, setCpf] = useState("");
  const [procurando, setProcurando] = useState(false); // "Não achei o código" aberto
  const iaLigada = useAssistenteLigado();
  // O chamado aberto foi por causa de um produto +18? (e não "Chamar atendente")
  const chamadoDaConferencia = useRef(false);

  const precisaConferir = itens.some((item) => item.produto.restrito);
  const liberado = chamado?.status === "liberado";
  const podePagar = itens.length > 0 && (!precisaConferir || liberado);
  const destaque = produtoEmDestaque(itens, ultimo);

  async function chamarAtendente(motivo: string, conferencia = false) {
    try {
      setChamado(
        await api<Chamado>("/chamados/", { metodo: "POST", corpo: { motivo } }),
      );
      chamadoDaConferencia.current = conferencia;
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  async function bipar(evento: FormEvent) {
    evento.preventDefault();
    const lido = codigo;
    setCodigo("");
    setErro("");
    try {
      const achado = await lerCodigo(lido);
      if (!achado)
        throw new Error("Não achamos este produto. Chame um atendente.");
      await incluir(achado.produto, achado.quantidade);
    } catch (e) {
      setErro((e as Error).message);
    }
    campo.current?.focus();
  }

  // Põe no carrinho: pelo leitor ou pelo "Não achei o código".
  async function incluir(produto: Produto, pesado: number | null) {
    if (porPeso(produto.unidade) && pesado === null)
      throw new Error(
        `${produto.nome} é vendido por peso: pese na balança e passe a etiqueta.`,
      );
    colocar(produto, pesado ?? 1);
    setUltimo(produto);
    if (produto.restrito && !chamado) await chamarAtendente(produto.nome, true);
  }

  function mudarQuantidade(item: Item, quanto: number) {
    setErro("");
    if (item.quantidade + quanto <= 0) {
      tirar(item.produto.id);
      campo.current?.focus();
      return;
    }
    try {
      colocar(item.produto, quanto);
    } catch (e) {
      setErro((e as Error).message);
    }
    campo.current?.focus();
  }

  useEffect(() => {
    if (chamado?.status !== "aberto") return;
    const relogio = setInterval(() => {
      api<Chamado>(`/chamados/${chamado.id}/`)
        .then(setChamado)
        .catch(() => {});
    }, 3000);
    return () => clearInterval(relogio);
  }, [chamado]);

  // O cliente tirou todos os produtos +18: o funcionário não precisa mais vir.
  useEffect(() => {
    if (chamado?.status !== "aberto" || precisaConferir) return;
    if (!chamadoDaConferencia.current) return;
    chamadoDaConferencia.current = false;
    api<Chamado>(`/chamados/${chamado.id}/cancelar/`, { metodo: "POST" })
      .then(() => setChamado(null))
      .catch(() => {});
  }, [chamado, precisaConferir]);

  useEffect(() => {
    if (!pago) return;
    const espera = setTimeout(() => {
      setPago(null);
      setUltimo(null);
      setChamado(null);
      setCpf("");
      esvaziar();
    }, 6000);
    return () => clearTimeout(espera);
  }, [pago, esvaziar]);

  useEffect(() => {
    // Atalho do funcionário para sair do totem: Ctrl + Alt + Shift + Q.
    function atalho(evento: KeyboardEvent) {
      if (
        evento.ctrlKey &&
        evento.altKey &&
        evento.shiftKey &&
        evento.code === "KeyQ"
      ) {
        evento.preventDefault();
        sair();
      }
    }
    window.addEventListener("keydown", atalho);
    return () => window.removeEventListener("keydown", atalho);
  }, [sair]);

  async function pagar(forma: Cobranca["forma"]) {
    setErro("");
    if (cpf && !cpfValido(cpf)) return setErro("Confira o CPF: os números não batem.");
    try {
      // Nasce a cobrança; a venda só existe quando o banco aprovar.
      const nova = await api<Cobranca>("/pagamentos/", {
        metodo: "POST",
        corpo: {
          pagamento: forma,
          chamado: precisaConferir ? chamado?.id : null,
          itens: itens.map((item) => ({
            produto: item.produto.codigo_barras,
            quantidade: item.quantidade,
          })),
          ...(cpf && { cpf: soNumeros(cpf) }),
        },
      });
      setCobranca(nova);
    } catch (e) {
      setCobranca(null);
      setErro((e as Error).message);
    }
  }

  if (pago) {
    return (
      <main className="totem totem-fim" aria-live="polite">
        <p className="totem-grande">Obrigado!</p>
        <p>
          Pagamento de{" "}
          <b className="mono">R$ {reais(paraCentavos(pago.total))}</b> aprovado.
        </p>
        {pago.cpf && <p className="mono">CPF na nota: {pago.cpf}</p>}
        <p className="fraco">Pode levar suas compras. Volte sempre.</p>
      </main>
    );
  }
  return (
    <main className="totem">
      {procurando && (
        <NaoAchei
          aoEscolher={async (produto) => {
            setProcurando(false);
            setErro("");
            try {
              await incluir(produto, null);
            } catch (e) {
              setErro((e as Error).message);
            }
            campo.current?.focus();
          }}
          aoFechar={() => {
            setProcurando(false);
            campo.current?.focus();
          }}
        />
      )}
      {cobranca && (
        <PainelPagamento
          cobranca={cobranca}
          aoMudar={setCobranca}
          aoPagar={(venda) => {
            setCobranca(null);
            setPago(venda);
          }}
          aoRefazer={pagar}
          aoFechar={() => {
            setCobranca(null);
            campo.current?.focus();
          }}
        />
      )}
      <header className="totem-topo">
        <span className="marca">
          Balcão <span className="fraco">· passe seus produtos</span>
        </span>
        <div className="totem-acoes">
        {iaLigada && (
          <button type="button" className="botao claro" onClick={() => setProcurando(true)}>
            Não achei o código
          </button>
        )}
        <button
          type="button"
          className="botao claro"
          disabled={chamado?.status === "aberto"}
          onClick={() => chamarAtendente("Ajuda no totem")}
        >
          {chamado?.status === "aberto"
            ? "Atendente a caminho"
            : "Chamar atendente"}
        </button>
        </div>
      </header>

      <form onSubmit={bipar} className="totem-leitor">
        <label>
          <span className="so-leitor">Código de barras</span>
          <input
            ref={campo}
            autoFocus
            required
            inputMode="numeric"
            placeholder="Passe o código de barras no leitor"
            value={codigo}
            onChange={(e) => setCodigo(e.target.value.trim())}
          />
        </label>
      </form>

      <section
        className="totem-ultimo"
        aria-label="Último item"
        aria-live="polite"
      >
        {destaque ? (
          <>
            <span className="fraco">
              Confira se é este o produto na sua mão:
            </span>
            <span className="totem-grande">{destaque.nome}</span>
            {destaque.descricao && <span>{destaque.descricao}</span>}
            <span className="mono">
              R$ {reais(paraCentavos(destaque.preco))}
              <span className="fraco"> · código {destaque.codigo_barras}</span>
            </span>
          </>
        ) : (
          <span className="totem-grande fraco">Passe o primeiro produto</span>
        )}
      </section>

      <section className="totem-lista" aria-label="Sua compra">
        <table className="tabela">
          <caption>Sua compra</caption>
          <tbody>
            {itens.map((item) => (
              <tr key={item.produto.id}>
                <td>
                  {porPeso(item.produto.unidade) ? (
                    <span className="mono">
                      {textoQuantidade(item.quantidade, "kg")}
                    </span>
                  ) : (
                  <div className="qtd">
                    <button
                      type="button"
                      aria-label={`Um a menos de ${item.produto.nome}`}
                      onClick={() => mudarQuantidade(item, -1)}
                    >
                      −
                    </button>
                    <span className="mono">{item.quantidade}</span>
                    <button
                      type="button"
                      aria-label={`Um a mais de ${item.produto.nome}`}
                      onClick={() => mudarQuantidade(item, 1)}
                    >
                      +
                    </button>
                  </div>
                  )}
                </td>
                <td>
                  {item.produto.nome}
                  {item.produto.restrito && !liberado && (
                    <span className="aviso-18">
                      precisa da conferência de um funcionário
                    </span>
                  )}
                </td>
                <td className="num mono">{reais(subtotal(item))}</td>
                <td>
                  <button
                    type="button"
                    className="remover"
                    aria-label={`Tirar ${item.produto.nome}`}
                    onClick={() => tirar(item.produto.id)}
                  >
                    ×
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="totem-rodape">
        {erro && (
          <p role="alert" className="alerta">
            {erro}
          </p>
        )}
        {precisaConferir && !liberado && (
          <p role="status" className="alerta">
            Um funcionário foi chamado para conferir. O pagamento libera em
            seguida.
          </p>
        )}
        {liberado && (
          <p role="status" className="ok">
            Liberado por {chamado?.liberado_por}. Pode pagar.
          </p>
        )}
        <div className="totem-pagar">
          <div className="etiqueta">
            <span className="forte">
              TOTAL · {textoItens(quantidadeDeItens(itens))}
            </span>
            <span className="etiqueta-valor mono">
              <span>R$</span>
              {reais(totalEmCentavos(itens))}
            </span>
          </div>
          <label className="cpf-nota">
            CPF na nota (opcional)
            <input
              inputMode="numeric"
              placeholder="000.000.000-00"
              value={cpf}
              onChange={(e) => setCpf(formatarCpf(e.target.value))}
              aria-invalid={cpf.length === 14 && !cpfValido(cpf)}
            />
          </label>
          <div className="totem-botoes">
            <button
              type="button"
              className="botao enorme"
              disabled={!podePagar}
              onClick={() => pagar("pix")}
            >
              Pagar com Pix
            </button>
            <button
              type="button"
              className="botao enorme claro"
              disabled={!podePagar}
              onClick={() => pagar("cartao")}
            >
              Pagar com cartão
            </button>
          </div>
        </div>
        <p className="fraco pequeno">
          Pagamento simulado: nenhum dinheiro de verdade passa por aqui.
        </p>
      </section>
    </main>
  );
}