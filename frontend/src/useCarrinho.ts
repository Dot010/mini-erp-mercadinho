import { useCallback, useRef, useState } from "react";
import { adicionar, remover, type Item } from "./carrinho";
import type { Produto } from "./tipos";

export function useCarrinho() {
  const [itens, setItens] = useState<Item[]>([]);
  // O ref guarda a lista mais nova na hora, sem esperar o React redesenhar.
  // Assim, dois bipes muito rápidos não se atropelam.
  const itensAgora = useRef<Item[]>([]);

  const mudar = useCallback((novos: Item[]) => {
    itensAgora.current = novos;
    setItens(novos);
  }, []);

  const colocar = useCallback(
    (produto: Produto, quantidade: number) =>
      mudar(adicionar(itensAgora.current, produto, quantidade)),
    [mudar],
  );

  const tirar = useCallback(
    (produtoId: number) => mudar(remover(itensAgora.current, produtoId)),
    [mudar],
  );

  const esvaziar = useCallback(() => mudar([]), [mudar]);

  return { itens, colocar, tirar, esvaziar };
}