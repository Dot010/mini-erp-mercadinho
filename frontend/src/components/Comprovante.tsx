import { paraCentavos, reais } from "../dinheiro";
import { porPeso, textoQuantidade } from "../quantidade";
import { NOME_PAGAMENTO, type Venda } from "../tipos";

type Props = { venda: Venda; aoFechar: () => void };

// O "cupom" para o cliente. Não é nota fiscal: a NFC-e de verdade precisa de
// certificado digital e de um credenciamento na Sefaz, e isso fica fora do projeto.
export function Comprovante({ venda, aoFechar }: Props) {
  const quando = new Date(venda.criada_em).toLocaleString("pt-BR", {
    dateStyle: "short",
    timeStyle: "short",
  });
  const desconto = paraCentavos(venda.desconto);

  return (
    <div className="pagamento-fundo">
      <section className="comprovante" role="dialog" aria-modal="true" aria-label="Comprovante">
        <header>
          <b>BALCÃO · MERCADINHO</b>
          <span>Venda #{venda.id} · {quando}</span>
          <span>Caixa: {venda.operador}</span>
        </header>
        <table>
          <tbody>
            {venda.itens.map((item, i) => (
              <tr key={i}>
                <td>
                  {porPeso(item.unidade)
                    ? `${textoQuantidade(item.quantidade, "kg")} ${item.produto} × ${reais(paraCentavos(item.preco_unitario))}/kg`
                    : `${item.quantidade} × ${item.produto}`}
                </td>
                <td className="num">{reais(paraCentavos(item.subtotal))}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <dl>
          {desconto > 0 && (
            <>
              <dt>Desconto</dt>
              <dd>−{reais(desconto)}</dd>
            </>
          )}
          <dt className="forte">TOTAL R$</dt>
          <dd className="forte">{reais(paraCentavos(venda.total))}</dd>
          <dt>{NOME_PAGAMENTO[venda.pagamento]}</dt>
          <dd>{reais(paraCentavos(venda.recebido ?? venda.total))}</dd>
          {venda.troco && (
            <>
              <dt>Troco</dt>
              <dd>{reais(paraCentavos(venda.troco))}</dd>
            </>
          )}
          {venda.cliente && (
            <>
              <dt>Cliente</dt>
              <dd>{venda.cliente}</dd>
            </>
          )}
          {venda.cpf && (
            <>
              <dt>CPF</dt>
              <dd>{venda.cpf}</dd>
            </>
          )}
        </dl>
        <p className="comprovante-aviso">NÃO É DOCUMENTO FISCAL</p>
        <div className="acoes nao-imprime">
          <button type="button" className="botao" onClick={() => window.print()}>
            Imprimir
          </button>
          <button type="button" className="link" onClick={aoFechar}>
            Fechar
          </button>
        </div>
      </section>
    </div>
  );
}
