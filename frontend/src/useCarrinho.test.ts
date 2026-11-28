import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { produto } from "./teste-produtos";
import { useCarrinho } from "./useCarrinho";

describe("useCarrinho", () => {
  it("dois bipes no mesmo instante não se atropelam", () => {
    const { result } = renderHook(() => useCarrinho());
    const leite = produto(1);

    // Os dois acontecem antes de o React redesenhar: é o leitor rápido.
    act(() => {
      result.current.colocar(leite, 1);
      result.current.colocar(leite, 1);
    });

    expect(result.current.itens[0].quantidade).toBe(2);
  });

  it("tirar e esvaziar", () => {
    const { result } = renderHook(() => useCarrinho());

    act(() => {
      result.current.colocar(produto(1), 1);
      result.current.colocar(produto(2), 1);
    });
    act(() => result.current.tirar(1));
    expect(result.current.itens.map((item) => item.produto.id)).toEqual([2]);

    act(() => result.current.esvaziar());
    expect(result.current.itens).toEqual([]);
  });

  it("as funções continuam as mesmas entre um desenho e outro", () => {
    const { result, rerender } = renderHook(() => useCarrinho());
    const antes = result.current.esvaziar;

    rerender();

    expect(result.current.esvaziar).toBe(antes);
  });
});
