import { Link } from "@tanstack/react-router";
import { PriorityBadge } from "@/components/fila/PriorityBadge";
import { nomeCondominio, tempoDecorrido, type Ocorrencia } from "@/lib/ocorrencias";
import { cn } from "@/lib/utils";

export function CartaoOcorrencia({
  ocorrencia: o,
  demonstracao,
}: {
  ocorrencia: Ocorrencia;
  demonstracao: boolean;
}) {
  const idParam = demonstracao ? `demo-${o.id}` : String(o.id);
  const condominio = o.condominioNome ?? nomeCondominio(o.condominioId);

  return (
    <Link
      to="/ocorrencia/$id"
      params={{ id: idParam }}
      className={cn(
        "group flex h-full flex-col gap-3 rounded-2xl border bg-card p-5 shadow-card",
        "transition-all hover:border-primary/40 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
      )}
    >
      <div className="flex items-start justify-between gap-2">
        {o.semClassificacao
          ? <span className="rounded-full bg-muted px-2.5 py-1 text-xs font-semibold">Não classificada</span>
          : <PriorityBadge prioridade={o.prioridade} />}
        <span className="shrink-0 text-xs text-muted-foreground">
          {tempoDecorrido(o.minutosAtras)}
        </span>
      </div>

      <h3 className="line-clamp-2 text-base font-semibold leading-snug text-foreground group-hover:text-primary">
        {o.titulo}
      </h3>

      {o.semClassificacao
        ? <p className="text-xs text-muted-foreground">não classificada, revisar</p>
        : o.fonte && <p className="text-xs text-muted-foreground">
            {o.fonte === "ia" ? "Classificado por IA" : "Classificado por regras"}
          </p>}

      <p className="truncate text-sm text-muted-foreground">
        {condominio}
        {o.origem ? ` • ${o.origem}` : ""}
      </p>
    </Link>
  );
}
