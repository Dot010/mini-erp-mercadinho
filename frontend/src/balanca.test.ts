import { describe, expect, it } from "vitest";
import { digitoEan13, lerEtiqueta } from "./balanca";
import { emGramas, quantidadeDeTexto, textoQuantidade } from "./quantidade";

describe("lerEtiqueta", () => {
  it("tira o código do produto e o peso da etiqueta", () => {
    expect(lerEtiqueta("2000020003577")).toEqual({ codigoBalanca: "00002", quantidade: 0.357 });
    expect(lerEtiqueta("2000010012503")).toEqual({ codigoBalanca: "00001", quantidade: 1.25 });
  });

  it("confere o dígito verificador como todo EAN-13", () => {
    expect(digitoEan13("400638133393")).toBe(1); // o exemplo clássico: 4006381333931
    expect(lerEtiqueta("2000020003578")).toBeNull(); // dígito errado: leitura ruim
  });

  it("código comum de produto não é etiqueta", () => {
    expect(lerEtiqueta("7890000000004")).toBeNull();
    expect(lerEtiqueta("200001")).toBeNull();
  });

  it("peso zero não vale", () => {
    expect(lerEtiqueta("200002000000" + digitoEan13("200002000000"))).toBeNull();
  });
});

describe("quantidades", () => {
  it("mostra quilos com 3 casas e unidades sem casas", () => {
    expect(textoQuantidade(0.35, "kg")).toBe("0,350 kg");
    expect(textoQuantidade(12, "un")).toBe("12");
  });

  it("conta em gramas para fugir do 0,1 + 0,2", () => {
    expect(0.1 + 0.2).not.toBe(0.3);
    expect(emGramas(0.1 + 0.2)).toBe(300);
  });

  it("entende o que a pessoa digita", () => {
    expect(quantidadeDeTexto("0,350")).toBe(0.35);
    expect(quantidadeDeTexto("2")).toBe(2);
    expect(quantidadeDeTexto("0")).toBeNull();
    expect(quantidadeDeTexto("1,2345")).toBeNull();
    expect(quantidadeDeTexto("abc")).toBeNull();
  });
});
