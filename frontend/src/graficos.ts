// Contas dos gráficos, separadas das telas para poder testar.
import { reais } from "./dinheiro";
import type { Pagamento } from "./tipos";

export const COR_PAGAMENTO: Record<Pagamento, string> = {
  pix: "var(--etiqueta)",
  cartao: "var(--tinta)",
  dinheiro: "var(--borda)",
  fiado: "var(--vermelho)",
};

export type Fatia = { rotulo: string; valor: number; cor: string; detalhe?: string };

// "conic-gradient" pinta um círculo em fatias: cada cor vai de X% a Y% da volta.
export function fundoDaRosca(fatias: Fatia[]) {
  const total = fatias.reduce((soma, fatia) => soma + fatia.valor, 0);
  if (total === 0) return "var(--linha-clara)";
  let andou = 0;
  const partes = fatias.map((fatia) => {
    const de = (andou / total) * 100;
    andou += fatia.valor;
    const ate = (andou / total) * 100;
    return `${fatia.cor} ${de.toFixed(2)}% ${ate.toFixed(2)}%`;
  });
  return `conic-gradient(${partes.join(", ")})`;
}

// "↑ 12% vs ontem": compara dois valores em centavos.
export function comparacao(hoje: number, ontem: number) {
  if (ontem === 0) return hoje === 0 ? "igual a ontem" : "ontem: sem vendas";
  // Começo do dia, sem vendas ainda: mostrar "↓ 100%" só assusta.
  if (hoje === 0) return `ontem: R$ ${reais(ontem)}`;
  const diferenca = Math.round(((hoje - ontem) / ontem) * 100);
  if (diferenca === 0) return "igual a ontem";
  return `${diferenca > 0 ? "↑" : "↓"} ${Math.abs(diferenca)}% vs ontem`;
}

// Margem de um produto em %, a partir de preço e custo em centavos.
export function margem(precoCentavos: number, custoCentavos: number) {
  if (precoCentavos === 0) return 0;
  return Math.round(((precoCentavos - custoCentavos) / precoCentavos) * 100);
}

// Quantos dias faltam até uma data "AAAA-MM-DD" (negativo = já passou).
export function diasAte(iso: string, hoje = new Date()) {
  const [ano, mes, dia] = iso.split("-").map(Number);
  const alvo = Date.UTC(ano, mes - 1, dia);
  const base = Date.UTC(hoje.getFullYear(), hoje.getMonth(), hoje.getDate());
  return Math.round((alvo - base) / 86_400_000);
}

export function dataBR(iso: string) {
  const [ano, mes, dia] = iso.split("-");
  return `${dia}/${mes}/${ano}`;
}
