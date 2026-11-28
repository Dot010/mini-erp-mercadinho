import { fundoDaRosca, type Fatia } from "../graficos";

type Props = { titulo: string; fatias: Fatia[]; centro: string; legendaCentro: string };

// Gráfico de rosca só com CSS: um círculo pintado com conic-gradient e um
// círculo menor por cima, que vira o "buraco" com o total no meio.
export function Rosca({ titulo, fatias, centro, legendaCentro }: Props) {
  const descricao = fatias.map((fatia) => `${fatia.rotulo}: ${fatia.detalhe ?? fatia.valor}`).join("; ");
  return (
    <figure className="rosca">
      <figcaption>{titulo}</figcaption>
      <div className="rosca-corpo">
        <div
          className="rosca-anel"
          style={{ background: fundoDaRosca(fatias) }}
          role="img"
          aria-label={`${titulo}. ${descricao}`}
        >
          <div className="rosca-centro">
            <strong className="mono">{centro}</strong>
            <span>{legendaCentro}</span>
          </div>
        </div>
        <ul className="rosca-legenda">
          {fatias.map((fatia) => (
            <li key={fatia.rotulo}>
              <span className="rosca-cor" style={{ background: fatia.cor }} aria-hidden="true" />
              <span>{fatia.rotulo}</span>
              <span className="mono">{fatia.detalhe ?? fatia.valor}</span>
            </li>
          ))}
        </ul>
      </div>
    </figure>
  );
}
