import { createContext, useContext, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useIsMobile } from "@/hooks/use-mobile";

const BarraContext = createContext<HTMLElement | null>(null);

/** Cria, só no celular, a barra fixa no rodapé que recebe os botões de decisão da tela. */
export function BarraPolegar({ children }: { children: ReactNode }) {
  const celular = useIsMobile();
  const [barra, setBarra] = useState<HTMLElement | null>(null);
  return (
    <BarraContext.Provider value={barra}>
      {children}
      {celular && (
        <div
          ref={setBarra}
          role="group"
          aria-label="Ações"
          className="contra-toque-duplo fixed inset-x-0 bottom-0 z-20 flex gap-2.5 border-t bg-card px-4 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3 empty:hidden *:h-auto *:min-h-13! *:min-w-0 *:flex-auto *:rounded-[14px]! *:whitespace-normal *:px-2 *:py-1 *:text-[15px]! *:leading-tight max-[359px]:[&_svg]:hidden"
        />
      )}
    </BarraContext.Provider>
  );
}

/** Leva os botões para a barra no celular; no computador eles ficam onde estão. */
export function NoPolegar({ ativo = true, children }: { ativo?: boolean; children: ReactNode }) {
  const barra = useContext(BarraContext);
  return ativo && barra ? createPortal(children, barra) : children;
}
