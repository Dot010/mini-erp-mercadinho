import { paraCentavos, reais } from "../dinheiro";
import { dataBR } from "../graficos";

type Dia = { dia: string; vendas: number; total: string };

// Vendas por dia em colunas. A última coluna (o dia mais recente) fica em preto.
export function Colunas({ dias }: { dias: Dia[] }) {
  if (dias.length === 0) return <p className="fraco vazio">Sem vendas no período.</p>;
  const maior = Math.max(...dias.map((d) => paraCentavos(d.total)), 1);
  const pular = Math.ceil(dias.length / 10); // no máximo ~10 datas embaixo

  return (
    <figure className="colunas">
      <figcaption>Vendas por dia</figcaption>
      <ol>
        {dias.map((dia, i) => {
          const texto = `${dataBR(dia.dia)}: R$ ${reais(paraCentavos(dia.total))} em ${dia.vendas} vendas`;
          return (
            <li key={dia.dia} title={texto}>
              <span
                className={i === dias.length - 1 ? "coluna coluna-ultima" : "coluna"}
                style={{ height: `${(paraCentavos(dia.total) / maior) * 100}%` }}
              />
              <span className="so-leitor">{texto}</span>
              <span className="coluna-dia mono" aria-hidden="true">
                {i % pular === 0 || i === dias.length - 1 ? dia.dia.slice(8) : ""}
              </span>
            </li>
          );
        })}
      </ol>
    </figure>
  );
}
