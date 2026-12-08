import { Link } from "@tanstack/react-router";
import { PriorityBadge, SemClassificacaoBadge } from "./PriorityBadge";
import { nomeCondominio, tempoDecorrido, type Ocorrencia } from "@/lib/ocorrencias";
import { cn } from "@/lib/utils";

const barra: Record<Ocorrencia["prioridade"], string> = {
  urgente: "before:bg-urgente",
  alta: "before:bg-alta",
  normal: "before:bg-normal",
  baixa: "before:bg-baixa",
};

export function CartaoOcorrencia({
  ocorrencia,
  demonstracao = false,
}: {
  ocorrencia: Ocorrencia;
  demonstracao?: boolean;
}) {
  const origem =
    ocorrencia.origem === "WhatsApp" && !demonstracao ? "WhatsApp, registrada pelo síndico" : ocorrencia.origem;
  const regras = ocorrencia.fonte === "regras";
  return (
    <Link
      to="/ocorrencia/$id"
      params={{ id: demonstracao ? `demo-${ocorrencia.id}` : String(ocorrencia.id) }}
      className={cn(
        "relative flex h-full min-h-11 flex-col gap-2 overflow-hidden rounded-[14px] border border-linha bg-card py-3.5 pl-5 pr-3.5 text-card-foreground transition-shadow wrap-anywhere md:min-h-28",
        "before:absolute before:inset-y-0 before:left-0",
        "hover:shadow-card-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        !ocorrencia.semClassificacao && barra[ocorrencia.prioridade],
        ocorrencia.prioridade === "urgente" ? "before:w-2" : "before:w-1",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        {ocorrencia.semClassificacao ? (
          <SemClassificacaoBadge />
        ) : (
          <PriorityBadge prioridade={ocorrencia.prioridade} />
        )}
        <span className="shrink-0 font-mono text-xs text-muted-foreground">
          {tempoDecorrido(ocorrencia.minutosAtras)}
        </span>
      </div>
      <h3 className="line-clamp-3 text-base font-semibold leading-[1.35] md:text-[15px]">{ocorrencia.titulo}</h3>
      <p className="text-[13px] text-muted-foreground">
        {ocorrencia.condominioNome ?? nomeCondominio(ocorrencia.condominioId)} · {origem}
      </p>
      {(ocorrencia.marcaAcao || regras) && (
        <p className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
          {ocorrencia.marcaAcao && (
            <span className="font-semibold text-primary">{ocorrencia.marcaAcao}</span>
          )}
          {regras && <span className="text-muted-foreground">Classificado por regras</span>}
        </p>
      )}
    </Link>
  );
}
