import { describe, expect, it } from "vitest";
import { cpfValido, formatarCpf } from "./documentos";

describe("cpfValido", () => {
  it("aceita um CPF com os dígitos certos, com ou sem pontos", () => {
    expect(cpfValido("52998224725")).toBe(true);
    expect(cpfValido("529.982.247-25")).toBe(true);
  });

  it("recusa dígito errado, todos iguais e tamanho errado", () => {
    expect(cpfValido("52998224724")).toBe(false);
    expect(cpfValido("111.111.111-11")).toBe(false);
    expect(cpfValido("123")).toBe(false);
  });
});

describe("formatarCpf", () => {
  it("põe os pontos e o traço enquanto digita", () => {
    expect(formatarCpf("529")).toBe("529");
    expect(formatarCpf("5299")).toBe("529.9");
    expect(formatarCpf("5299822")).toBe("529.982.2");
    expect(formatarCpf("52998224725")).toBe("529.982.247-25");
  });

  it("ignora letras e o que passar de 11 números", () => {
    expect(formatarCpf("529a982b24725999")).toBe("529.982.247-25");
  });
});
