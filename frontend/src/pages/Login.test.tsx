import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ErroApi } from "../api";
import { AuthContexto } from "../auth/contexto";
import { Login } from "./Login";

function abrirLogin(entrar: () => Promise<never>) {
  render(
    <AuthContexto value={{ usuario: null, carregando: false, entrar, sair: () => {} }}>
      <MemoryRouter>
        <Login />
      </MemoryRouter>
    </AuthContexto>,
  );
}

async function tentarEntrar() {
  fireEvent.change(screen.getByLabelText("E-mail"), { target: { value: "bia@a.com" } });
  fireEvent.change(screen.getByLabelText("Senha"), { target: { value: "errada" } });
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Entrar" }));
  });
}

describe("Login", () => {
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it("senha errada mostra a mensagem da API", async () => {
    abrirLogin(() => Promise.reject(new ErroApi(401, "E-mail ou senha inválidos.")));

    await tentarEntrar();

    expect(screen.getByRole("alert").textContent).toBe("E-mail ou senha inválidos.");
  });

  it("no 429, conta para baixo e trava o botão", async () => {
    vi.useFakeTimers();
    abrirLogin(() => Promise.reject(new ErroApi(429, "Muitas tentativas.", 3)));

    await tentarEntrar();

    const botao = screen.getByRole("button", { name: "Entrar" }) as HTMLButtonElement;
    expect(screen.getByRole("alert").textContent).toContain("Tente de novo em 3 s");
    expect(botao.disabled).toBe(true);

    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    expect(screen.getByRole("alert").textContent).toContain("Tente de novo em 2 s");

    // Um segundo por vez: cada "tique" agenda o próximo (o efeito em cadeia).
    for (const _ of [1, 2]) {
      await act(async () => {
        vi.advanceTimersByTime(1000);
      });
    }
    expect(screen.queryByRole("alert")).toBeNull();
    expect(botao.disabled).toBe(false);
  });
});
