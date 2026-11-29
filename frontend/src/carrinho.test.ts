import { describe, expect, it } from "vitest";
import {
  adicionar,
  produtoEmDestaque,
  quantidadeDeItens,
  remover,
  textoItens,
  totalEmCentavos,
} from "./carrinho";
import { produto } from "./teste-produtos";

describe("adicionar", () => {
  it("bipar o mesmo produto duas vezes soma a quantidade", () => {
    const leite = produto(1);
    const itens = adicionar(adicionar([], leite, 1), leite, 1);

    expect(itens).toHaveLength(1);
    expect(itens[0].quantidade).toBe(2);
  });

  it("não passa do estoque", () => {
    const leite = produto(1, { estoque: 1 });

    expect(() => adicionar([{ produto: leite, quantidade: 1 }], leite, 1)).toThrow(
      "só tem 1 no estoque",
    );
  });

  it("não vende produto inativo", () => {
    expect(() => adicionar([], produto(1, { ativo: false }), 1)).toThrow("não está à venda");
  });
});

describe("contas do carrinho", () => {
  const itens = [
    { produto: produto(1, { preco: "5.29" }), quantidade: 2 },
    { produto: produto(2, { preco: "27.90" }), quantidade: 1 },
  ];

  it("soma o total em centavos", () => {
    expect(totalEmCentavos(itens)).toBe(3848);
  });

  it("conta as unidades", () => {
    expect(quantidadeDeItens(itens)).toBe(3);
  });

  it("remover tira só aquele produto", () => {
    expect(remover(itens, 1).map((item) => item.produto.id)).toEqual([2]);
  });
});

describe("textoItens", () => {
  it("usa o singular só para 1", () => {
    expect(textoItens(0)).toBe("0 itens");
    expect(textoItens(1)).toBe("1 item");
    expect(textoItens(2)).toBe("2 itens");
  });
});

describe("produtoEmDestaque", () => {
  const leite = produto(1);
  const cafe = produto(2);

  it("mostra o último bipado", () => {
    const itens = [
      { produto: leite, quantidade: 1 },
      { produto: cafe, quantidade: 1 },
    ];
    expect(produtoEmDestaque(itens, cafe)).toBe(cafe);
  });

  it("se o último saiu do carrinho, mostra o anterior", () => {
    expect(produtoEmDestaque([{ produto: leite, quantidade: 1 }], cafe)).toBe(leite);
  });

  it("com o carrinho vazio, não mostra nada", () => {
    expect(produtoEmDestaque([], cafe)).toBeNull();
  });
});

describe("produtos por peso", () => {
  const queijo = produto(9, { nome: "Queijo", preco: "49.90", unidade: "kg", estoque: 2 });

  it("soma os pesos sem o erro do 0,1 + 0,2", () => {
    const itens = adicionar(adicionar([], queijo, 0.1), queijo, 0.2);

    expect(itens[0].quantidade).toBe(0.3);
  });

  it("arredonda o subtotal no centavo como o servidor", () => {
    // 0,357 kg x R$ 49,90 = 17,8143 -> R$ 17,81
    expect(totalEmCentavos([{ produto: queijo, quantidade: 0.357 }])).toBe(1781);
  });

  it("produto por peso conta como 1 item", () => {
    const itens = [
      { produto: queijo, quantidade: 0.357 },
      { produto: produto(1), quantidade: 2 },
    ];

    expect(quantidadeDeItens(itens)).toBe(3);
  });

  it("produto por unidade não aceita quantidade quebrada", () => {
    expect(() => adicionar([], produto(1), 1.5)).toThrow("número inteiro");
  });

  it("o aviso de estoque mostra os quilos", () => {
    expect(() => adicionar([], queijo, 2.5)).toThrow("só tem 2,000 kg no estoque");
  });
});
