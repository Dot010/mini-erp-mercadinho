import type { Produto } from "./tipos";

// Produtos de mentira, só para os testes.
export function produto(id: number, extra: Partial<Produto> = {}): Produto {
  return {
    id,
    nome: `Produto ${id}`,
    codigo_barras: `789000000000${id}`,
    preco: "5.29",
    estoque: 10,
    ativo: true,
    restrito: false,
    ...extra,
  };
}
