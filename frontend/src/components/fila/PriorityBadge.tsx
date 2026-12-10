import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";
import { PRIORIDADES, type Prioridade } from "@/lib/ocorrencias";

export const priorityBadgeVariants = cva(
  "inline-flex shrink-0 items-center gap-1.5 rounded-full font-semibold",
  {
    variants: {
      prioridade: {
        urgente: "bg-red-100 text-red-800",
        alta: "bg-orange-100 text-orange-800",
        normal: "bg-blue-100 text-blue-800",
        baixa: "bg-zinc-100 text-zinc-600",
      },
      size: {
        sm: "h-6 px-2.5 text-xs",
        md: "h-7 px-3 text-sm",
      },
    },
    defaultVariants: { size: "sm" },
  },
);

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