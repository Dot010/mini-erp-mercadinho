import { api } from "./api";
import { lerEtiqueta } from "./balanca";
import type { Produto } from "./tipos";

export type Lido = { produto: Produto; quantidade: number | null };

// O que o leitor de código de barras leu: um produto comum ou a etiqueta da balança.
// Na etiqueta, o peso já vem junto (quantidade); no produto comum, quantidade é null.
export async function lerCodigo(codigo: string): Promise<Lido | null> {
  const etiqueta = lerEtiqueta(codigo);
  if (etiqueta) {
    const achados = await api<Produto[]>(`/produtos/?balanca=${etiqueta.codigoBalanca}`);
    return achados[0] ? { produto: achados[0], quantidade: etiqueta.quantidade } : null;
  }
  const achados = await api<Produto[]>(`/produtos/?codigo=${encodeURIComponent(codigo)}`);
  return achados[0] ? { produto: achados[0], quantidade: null } : null;
}
