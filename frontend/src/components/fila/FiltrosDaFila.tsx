import { X } from "lucide-react";
import { IconeCondominio, IconePrioridade } from "@/components/identidade";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { PRIORIDADES, type Condominio, type Prioridade } from "@/lib/ocorrencias";
import { cn } from "@/lib/utils";

const TODOS = "todos";

const botao =
  "relative flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-lg border bg-surface text-primary transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring data-[state=open]:bg-accent md:size-10 [&_svg]:size-[22px] md:[&_svg]:size-5";

const item = "cursor-pointer gap-3 py-2 text-sm max-md:min-h-11";

function MarcaAtiva() {
  return (
    <span
      aria-hidden="true"
      className="absolute right-1.5 top-1.5 size-2 rounded-full bg-primary ring-2 ring-surface"
    />
  );
}

export function FiltroCondominio({
  condominios,
  valor,
  aoMudar,
}: {
  condominios: Condominio[];
  valor: string | undefined;
  aoMudar: (valor: string | undefined) => void;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button type="button" aria-label="Trocar condomínio" className={botao}>
          <IconeCondominio />
          {valor && <MarcaAtiva />}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72 max-w-[calc(100vw-2rem)] rounded-lg">
        <DropdownMenuLabel className="text-xs font-medium text-muted-foreground">Condomínio</DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={valor ?? TODOS}
          onValueChange={(v) => aoMudar(v === TODOS ? undefined : v)}
        >
          <DropdownMenuRadioItem value={TODOS} className={item}>
            Todos os condomínios
          </DropdownMenuRadioItem>
          {condominios.map((c) => (
            <DropdownMenuRadioItem key={c.id} value={c.id} className={item}>
              {c.nome}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function FiltroPrioridade({
  contagem,
  valor,
  aoMudar,
}: {
  contagem: Record<Prioridade, number>;
  valor: Prioridade | undefined;
  aoMudar: (valor: Prioridade | undefined) => void;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button type="button" aria-label="Filtrar por prioridade" className={botao}>
          <IconePrioridade />
          {valor && <MarcaAtiva />}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56 rounded-lg">
        <DropdownMenuLabel className="text-xs font-medium text-muted-foreground">Prioridade</DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={valor ?? TODOS}
          onValueChange={(v) => aoMudar(v === TODOS ? undefined : (v as Prioridade))}
        >
          <DropdownMenuRadioItem value={TODOS} className={item}>
            Todas as prioridades
          </DropdownMenuRadioItem>
          {PRIORIDADES.map((p) => (
            <DropdownMenuRadioItem key={p.id} value={p.id} className={item}>
              {p.label}
              <span className="ml-auto font-mono text-xs text-muted-foreground">{contagem[p.id]}</span>
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function FiltrosAtivos({
  filtros,
  aoLimpar,
  className,
}: {
  filtros: { rotulo: string; aoRemover: () => void }[];
  aoLimpar: () => void;
  className?: string;
}) {
  if (!filtros.length) return null;
  return (
    <div className={cn("flex flex-wrap items-center gap-2", className)}>
      {filtros.map((f) => (
        <button
          key={f.rotulo}
          type="button"
          onClick={f.aoRemover}
          aria-label={`Tirar o filtro ${f.rotulo}`}
          className="inline-flex h-8 max-w-full cursor-pointer items-center gap-1.5 rounded-full bg-accent pl-3 pr-2 text-[13px] font-medium text-accent-foreground transition-colors hover:bg-linha-verde focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring max-md:h-9"
        >
          <span className="truncate">{f.rotulo}</span>
          <X className="size-3.5 shrink-0" aria-hidden />
        </button>
      ))}
      <button
        type="button"
        onClick={aoLimpar}
        className="h-8 cursor-pointer rounded-md px-2 text-[13px] font-medium text-muted-foreground underline-offset-4 hover:text-foreground hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring max-md:h-9"
      >
        Limpar filtros
      </button>
    </div>
  );
}
