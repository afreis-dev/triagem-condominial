import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Secao({
  id,
  titulo,
  children,
  className,
}: {
  id?: string;
  titulo: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section id={id} className={cn("rounded-xl border bg-card p-4", className)}>
      <h2 className="mb-3 font-mono text-[11px] font-normal uppercase tracking-[1.5px] text-muted-foreground">
        {titulo}
      </h2>
      {children}
    </section>
  );
}

export function ErroCampo({ id, children }: { id?: string; children: ReactNode }) {
  return (
    <p id={id} className="mt-1.5 text-xs font-medium text-destructive">
      {children}
    </p>
  );
}

export const campoErro =
  "aria-[invalid=true]:border-destructive aria-[invalid=true]:bg-destructive/5 aria-[invalid=true]:ring-1 aria-[invalid=true]:ring-destructive/40";
