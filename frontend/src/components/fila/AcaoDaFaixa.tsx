import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";
import { cn } from "@/lib/utils";

type PropsAcao = ButtonHTMLAttributes<HTMLButtonElement> & {
  icone: ReactNode;
  rotulo: string;
  destaque?: boolean;
  contador?: number | undefined;
  soIconeNoComputador?: boolean;
};

/** Botão da faixa da fila: ladrilho com o nome embaixo no celular e pílula no computador. */
export const AcaoDaFaixa = forwardRef<HTMLButtonElement, PropsAcao>(function AcaoDaFaixa(
  { icone, rotulo, destaque = false, contador, soIconeNoComputador = false, className, ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type="button"
      className={cn(
        "relative flex min-w-0 cursor-pointer flex-col items-center gap-2 rounded-[18px] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed",
        "md:h-12 md:flex-row md:rounded-[14px] md:px-[18px]",
        destaque ? "md:bg-primary md:hover:bg-primary/90" : "md:border md:bg-card md:hover:bg-accent",
        soIconeNoComputador && "md:w-12 md:justify-center md:px-0",
        className,
      )}
      {...props}
    >
      <span
        className={cn(
          "flex size-14 items-center justify-center rounded-[18px] [&_svg]:size-6 md:size-auto md:rounded-none md:border-0 md:bg-transparent md:[&_svg]:size-5",
          destaque ? "bg-primary text-primary-foreground" : "border bg-card text-primary",
        )}
      >
        {icone}
      </span>
      <span
        className={cn(
          "text-[13px] md:text-[15px]",
          destaque ? "font-semibold text-primary md:text-primary-foreground" : "font-medium text-foreground",
          soIconeNoComputador && "md:sr-only",
        )}
      >
        {rotulo}
      </span>
      {contador !== undefined && contador > 0 && (
        <span
          aria-hidden="true"
          className="absolute -top-1.5 left-[calc(50%+12px)] flex h-[22px] min-w-[22px] items-center justify-center rounded-full border border-primary bg-card px-1.5 text-xs font-semibold text-primary md:static md:border-0"
        >
          {contador}
        </span>
      )}
    </button>
  );
});
