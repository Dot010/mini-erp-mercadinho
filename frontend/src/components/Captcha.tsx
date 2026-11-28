import { useEffect, useRef } from "react";

// O "você é um robô?" da Cloudflare (Turnstile). Só aparece se existir a
// chave pública VITE_TURNSTILE_SITEKEY e se a API pedir (depois de 3 erros).
export const CHAVE_TURNSTILE = import.meta.env.VITE_TURNSTILE_SITEKEY as string | undefined;

const SCRIPT = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";

type Turnstile = {
  render: (lugar: HTMLElement, opcoes: Record<string, unknown>) => string;
  remove: (id: string) => void;
};

declare global {
  interface Window {
    turnstile?: Turnstile;
  }
}

let carregando: Promise<void> | null = null;

function carregarScript() {
  carregando ??= new Promise((pronto, falhou) => {
    const tag = document.createElement("script");
    tag.src = SCRIPT;
    tag.async = true;
    tag.onload = () => pronto();
    tag.onerror = () => falhou(new Error("Não deu para carregar o Turnstile."));
    document.head.appendChild(tag);
  });
  return carregando;
}

export function Captcha({ aoResolver }: { aoResolver: (token: string) => void }) {
  const lugar = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!CHAVE_TURNSTILE) return;
    let id: string | undefined;
    let desmontou = false;

    carregarScript()
      .then(() => {
        if (desmontou || !lugar.current || !window.turnstile) return;
        id = window.turnstile.render(lugar.current, {
          sitekey: CHAVE_TURNSTILE,
          language: "pt-br",
          callback: aoResolver,
          "expired-callback": () => aoResolver(""),
        });
      })
      .catch(() => {});

    return () => {
      desmontou = true;
      if (id) window.turnstile?.remove(id);
    };
  }, [aoResolver]);

  return <div ref={lugar} />;
}
