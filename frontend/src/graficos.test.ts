import { describe, expect, it } from "vitest";
import { comparacao, diasAte, fundoDaRosca, margem } from "./graficos";

describe("fundoDaRosca", () => {
  it("divide a volta pelo tamanho de cada fatia", () => {
    const fundo = fundoDaRosca([
      { rotulo: "Pix", valor: 3, cor: "amarelo" },
      { rotulo: "Cartão", valor: 1, cor: "preto" },
    ]);

    expect(fundo).toBe("conic-gradient(amarelo 0.00% 75.00%, preto 75.00% 100.00%)");
  });

  it("sem nada, fica um anel cinza", () => {
    expect(fundoDaRosca([{ rotulo: "Pix", valor: 0, cor: "amarelo" }])).toBe("var(--linha-clara)");
  });
});

describe("comparacao", () => {
  it("mostra a seta e a porcentagem", () => {
    expect(comparacao(11200, 10000)).toBe("↑ 12% vs ontem");
    expect(comparacao(5000, 10000)).toBe("↓ 50% vs ontem");
  });

  it("não divide por zero", () => {
    expect(comparacao(5000, 0)).toBe("ontem: sem vendas");
    expect(comparacao(0, 0)).toBe("igual a ontem");
  });

  it("de manhã, sem vendas, mostra quanto foi ontem", () => {
    expect(comparacao(0, 24530)).toBe("ontem: R$ 245,30");
  });
});

describe("margem e validade", () => {
  it("margem em % do preço", () => {
    expect(margem(529, 380)).toBe(28);
  });

  it("conta os dias até a validade", () => {
    const hoje = new Date(2026, 10, 28);
    expect(diasAte("2026-12-01", hoje)).toBe(3);
    expect(diasAte("2026-11-27", hoje)).toBe(-1);
  });
});
