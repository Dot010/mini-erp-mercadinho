import type { Produto } from "./tipos";

// Produtos de mentira, só para os testes.
export function produto(id: number, extra: Partial<Produto> = {}): Produto {
  return {
    id,
    nome: `Produto ${id}`,
    codigo_barras: `789000000000${id}`,
    preco: "5.29",
    estoque: 10,
    estoque_minimo: 5,
    ativo: true,
    restrito: false,
    categoria: "mercearia",
    unidade: "un",
    descricao: "",
    validade: null,
    codigo_balanca: "",
    ...extra,
  };
}
