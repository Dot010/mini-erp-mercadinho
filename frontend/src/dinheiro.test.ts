import { describe, expect, it } from "vitest";
import { deTexto, paraApi, paraCentavos, reais } from "./dinheiro";

describe("paraCentavos", () => {
  it("transforma o texto da API em centavos inteiros", () => {
    expect(paraCentavos("27.90")).toBe(2790);
    expect(paraCentavos("27.9")).toBe(2790);
    expect(paraCentavos("5")).toBe(500);
  });

  it("não sofre com o 0,1 + 0,2 do JavaScript", () => {
    expect(paraCentavos("0.10") + paraCentavos("0.20")).toBe(30);
  });
});

describe("reais", () => {
  it("mostra no formato brasileiro", () => {
    expect(reais(529)).toBe("5,29");
    expect(reais(123456)).toBe("1.234,56");
  });
});

describe("deTexto e paraApi", () => {
  it("entende o jeito brasileiro de digitar", () => {
    expect(deTexto("50")).toBe(5000);
    expect(deTexto("50,5")).toBe(5050);
    expect(deTexto("1.234,56")).toBe(123456);
  });

  it("recusa o que não é dinheiro", () => {
    expect(deTexto("")).toBeNull();
    expect(deTexto("abc")).toBeNull();
    expect(deTexto("1,234")).toBeNull();
  });

  it("volta para o formato da API", () => {
    expect(paraApi(2210)).toBe("22.10");
  });
});
