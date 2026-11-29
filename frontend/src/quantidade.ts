import type { Unidade } from "./tipos";

// Quantidades: por kg vêm em gramas (0.35 = 350 g); o resto é inteiro.

const QUILOS = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const NUMERO = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 3 });

export function porPeso(unidade: Unidade) {
  return unidade === "kg";
}

// 0.35 kg -> "0,350 kg"; 12 un -> "12". Com a unidade só quando ela importa.
export function textoQuantidade(quantidade: number, unidade: Unidade) {
  if (porPeso(unidade)) return `${QUILOS.format(quantidade)} kg`;
  return NUMERO.format(quantidade);
}

// Arredonda nas gramas: 0.1 + 0.2 = 0.30000000000000004 no JavaScript.
export function emGramas(quantidade: number) {
  return Math.round(quantidade * 1000);
}

// O que a pessoa digita ("0,350", "1.5") vira número. Inválido ou zero vira null.
export function quantidadeDeTexto(texto: string): number | null {
  const limpo = texto.trim().replace(",", ".");
  if (!/^\d+(\.\d{1,3})?$/.test(limpo)) return null;
  const numero = Number(limpo);
  return numero > 0 ? numero : null;
}
