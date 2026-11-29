
export function paraCentavos(valor: string) {
  const [reais, centavos = "0"] = valor.split(".");
  return Number(reais) * 100 + Number(centavos.padEnd(2, "0"));
}

const formato = new Intl.NumberFormat("pt-BR", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function reais(centavos: number) {
  return formato.format(centavos / 100);
}
// O que a pessoa digita ("50", "50,5", "1.234,56") vira centavos. Texto inválido vira null.
export function deTexto(texto: string): number | null {
  const limpo = texto.trim().replace(/\./g, "").replace(",", ".");
  if (!/^\d+(\.\d{0,2})?$/.test(limpo)) return null;
  return paraCentavos(limpo);
}

// Centavos voltam a ser o texto que a API entende: 2210 -> "22.10".
export function paraApi(centavos: number) {
  return (centavos / 100).toFixed(2);
}
