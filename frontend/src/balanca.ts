// A etiqueta da balança é um código de barras EAN-13 que começa com 2:
//
//   2  00002  000357  7
//   |    |       |    └ dígito verificador (a mesma conta de todo EAN-13)
//   |    |       └ peso em gramas (0,357 kg)
//   |    └ o código do produto na balança
//   └ "2" = código de uso interno da loja
//
// Existem balanças que imprimem o preço no lugar do peso; aqui usamos o modo peso,
// porque o preço do sistema é a fonte da verdade.

export type Etiqueta = { codigoBalanca: string; quantidade: number };

export function digitoEan13(doze: string) {
  const soma = [...doze].reduce((total, c, i) => total + Number(c) * (i % 2 === 0 ? 1 : 3), 0);
  return (10 - (soma % 10)) % 10;
}

export function lerEtiqueta(codigo: string): Etiqueta | null {
  if (!/^2\d{12}$/.test(codigo)) return null;
  if (digitoEan13(codigo.slice(0, 12)) !== Number(codigo[12])) return null;
  const gramas = Number(codigo.slice(6, 12));
  if (gramas === 0) return null;
  return { codigoBalanca: codigo.slice(1, 6), quantidade: gramas / 1000 };
}
