import { useEffect, useState } from "react";
import { api } from "./api";

// O assistente só existe se o servidor tiver a chave da IA. Sem ela, os botões somem.
export function useAssistenteLigado() {
  const [ligado, setLigado] = useState(false);
  useEffect(() => {
    api<{ ligado: boolean }>("/assistente/")
      .then((status) => setLigado(status.ligado))
      .catch(() => setLigado(false));
  }, []);
  return ligado;
}
