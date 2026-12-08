import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";
import { PRIORIDADES, type Prioridade } from "@/lib/ocorrencias";

export const priorityBadgeVariants = cva(
  "inline-flex shrink-0 items-center gap-1.5 rounded-full font-semibold",
  {
    variants: {
      prioridade: {
        urgente: "bg-urgente-soft text-urgente-texto",
        alta: "bg-alta-soft text-alta-texto",
        normal: "bg-normal-soft text-normal-texto",
        baixa: "bg-baixa-soft text-baixa-texto",
      },
      size: {
        sm: "px-2.5 py-1 text-xs",
        md: "px-3 py-1 text-[13px] leading-5",
      },
    },
    defaultVariants: { size: "sm" },
  },
);

export function SemClassificacaoBadge({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center rounded-full bg-muted px-2.5 py-1 text-xs font-semibold text-subtexto",
        className,
      )}
    >
      Não classificada
    </span>
  );
}

export function PriorityBadge({
  prioridade,
  size,
  className,
}: { prioridade: Prioridade; className?: string } & Pick<
  VariantProps<typeof priorityBadgeVariants>,
  "size"
>) {
  const label = PRIORIDADES.find((p) => p.id === prioridade)?.label;
  return (
    <span className={cn(priorityBadgeVariants({ prioridade, size }), className)}>{label}</span>
  );
}
