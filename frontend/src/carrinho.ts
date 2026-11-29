import { paraCentavos } from "./dinheiro";
import { emGramas, porPeso, textoQuantidade } from "./quantidade";
import type { Produto } from "./tipos";

export type Item = { produto: Produto; quantidade: number };

export function adicionar(itens: Item[], produto: Produto, quantidade: number): Item[] {
  const jaTem = itens.find((item) => item.produto.id === produto.id);
  // Soma em gramas e volta: 0,1 kg + 0,2 kg dá 0,3 (e não 0,30000000000000004).
  const total = (emGramas(jaTem?.quantidade ?? 0) + emGramas(quantidade)) / 1000;

  if (!produto.ativo) throw new Error(`${produto.nome} não está à venda.`);
  if (!porPeso(produto.unidade) && !Number.isInteger(quantidade)) {
    throw new Error(`${produto.nome} é vendido por unidade: use um número inteiro.`);
  }
  if (total > produto.estoque) {
    const tem = textoQuantidade(produto.estoque, produto.unidade);
    throw new Error(`${produto.nome} não entrou: só tem ${tem} no estoque.`);
  }

  if (jaTem) {
    return itens.map((item) =>
      item.produto.id === produto.id ? { ...item, quantidade: total } : item,
    );
  }
  return [...itens, { produto, quantidade }];
}

export function remover(itens: Item[], produtoId: number): Item[] {
  return itens.filter((item) => item.produto.id !== produtoId);
}

// Centavos x gramas / 1000, arredondado no centavo: a mesma conta do servidor.
export function subtotal(item: Item) {
  return Math.round((paraCentavos(item.produto.preco) * emGramas(item.quantidade)) / 1000);
}

export function totalEmCentavos(itens: Item[]) {
  return itens.reduce((soma, item) => soma + subtotal(item), 0);
}

// 0,350 kg de queijo conta como 1 item, e não como 0,35.
export function quantidadeDeItens(itens: Item[]) {
  return itens.reduce(
    (soma, item) => soma + (porPeso(item.produto.unidade) ? 1 : item.quantidade),
    0,
  );
}

export function textoItens(quantidade: number) {
  return quantidade === 1 ? "1 item" : `${quantidade} itens`;
}

// O destaque "Confira se é este o produto" do totem: o último bipado,
// mas só enquanto ele ainda estiver no carrinho. Se saiu, mostra o anterior.
export function produtoEmDestaque(itens: Item[], ultimo: Produto | null) {
  if (ultimo && itens.some((item) => item.produto.id === ultimo.id)) return ultimo;
  return itens.at(-1)?.produto ?? null;
}
