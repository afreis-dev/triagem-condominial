import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import { Building2, Filter, RefreshCw, Ticket } from "lucide-react";
import { toast } from "sonner";
import { AuthGuard } from "@/components/AuthGuard";
import { MenuSindico } from "@/components/MenuSindico";
import { AprovacaoLote } from "@/components/fila/AprovacaoLote";
import { ColarMensagemDialog } from "@/components/fila/ColarMensagemDialog";
import { CartaoOcorrencia } from "@/components/fila/CartaoOcorrencia";
import { EmptyState } from "@/components/fila/EmptyState";
import { FilterBar } from "@/components/fila/FilterBar";
import { Paginacao } from "@/components/fila/Paginacao";
import { Button } from "@/components/ui/button";
import {
  PRIORIDADES,
  STATUS,
  filtrarOcorrencias,
  paginar,
  type Prioridade,
  type Status,
} from "@/lib/ocorrencias";
import { useFilaApi } from "@/lib/fila-api";
import { cn } from "@/lib/utils";

interface FilaSearch {
  aba?: Status | undefined;
  condominio?: string | undefined;
  prioridade?: Prioridade | undefined;
  pagina?: number | undefined;
}

export const Route = createFileRoute("/fila")({
  validateSearch: (s: Record<string, unknown>): FilaSearch => {
    const aba = STATUS.some((x) => x.id === s["aba"]) ? (s["aba"] as Status) : undefined;
    const condominio = typeof s["condominio"] === "string" ? s["condominio"] : undefined;
    const prioridade = PRIORIDADES.some((p) => p.id === s["prioridade"])
      ? (s["prioridade"] as Prioridade)
      : undefined;
    const n = Number(s["pagina"]);
    const pagina = Number.isInteger(n) && n > 1 ? n : undefined;
    return { aba, condominio, prioridade, pagina };
  },
  head: () => ({
    meta: [
      { title: "Fila de ocorrências — Painel do Síndico" },
      {
        name: "description",
        content: "Fila de ocorrências dos condomínios por status, prioridade e condomínio.",
      },
      { property: "og:title", content: "Fila de ocorrências — Painel do Síndico" },
      {
        property: "og:description",
        content: "Acompanhe ocorrências novas, em andamento e concluídas dos seus condomínios.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: FilaProtegida,
});

function FilaProtegida() {
  return (
    <AuthGuard>
      <FilaPage />
    </AuthGuard>
  );
}

function useNomeSindico() {
  const [nome, setNome] = useState("Síndico");

  useEffect(() => {
    let cancelado = false;
    async function carregar() {
      try {
        const base = import.meta.env["VITE_API_URL"] as string | undefined;
        const res = await fetch(`${base ?? ""}/auth/me`, {
          credentials: "include",
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        if (!res.ok) return;
        const dados = (await res.json()) as {
          nome?: unknown;
          nomeCompleto?: unknown;
          sindico?: { nome?: unknown };
          usuario?: { nome?: unknown };
        };
        const vindo =
          typeof dados.nome === "string"
            ? dados.nome
            : typeof dados.nomeCompleto === "string"
              ? dados.nomeCompleto
              : typeof dados.sindico?.nome === "string"
                ? dados.sindico.nome
                : typeof dados.usuario?.nome === "string"
                  ? dados.usuario.nome
                  : "";
        if (!cancelado && vindo.trim()) setNome(vindo.trim().split(" ")[0] ?? vindo.trim());
      } catch {
        // mantém "Síndico" como fallback
      }
    }
    void carregar();
    return () => {
      cancelado = true;
    };
  }, []);

  return nome;
}

function FilaPage() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const fila = useFilaApi();
  const nomeSindico = useNomeSindico();
  const [mostrarFiltroCondominio, setMostrarFiltroCondominio] = useState(false);
  const [mostrarFiltros, setMostrarFiltros] = useState(false);

  const todas = useMemo(() => fila.data ?? [], [fila.data]);
  const condominios = useMemo(() => {
    if (!fila.data) return [];
    const nomes = new Map(fila.data.map((o) => [o.condominioId, o.condominioNome ?? o.condominioId]));
    return Array.from(nomes, ([id, nome]) => ({ id, nome }));
  }, [fila.data]);

  const aba = search.aba ?? "nova";
  const { condominio, prioridade } = search;

  const set = (patch: Partial<FilaSearch>) =>
    navigate({ search: (prev) => ({ ...prev, pagina: undefined, ...patch }), replace: true });

  const contagemUrgente = useMemo(
    () => filtrarOcorrencias(todas, { status: "nova", prioridade: "urgente" }).length,
    [todas],
  );

  const lista = useMemo(
    () => filtrarOcorrencias(todas, { status: aba, condominio, prioridade }),
    [todas, aba, condominio, prioridade],
  );

  const { itens, pagina, totalPaginas } = paginar(lista, search.pagina ?? 1);
  const abaInfo = STATUS.find((s) => s.id === aba)!;
  const filtrosAtivos = Boolean(condominio || prioridade);
  const limpar = () => set({ condominio: undefined, prioridade: undefined });

  function atualizarAposSalvar() {
    void fila.refetch();
    void navigate({ search: { aba: "nova" }, replace: true });
    toast.success("Ocorrência criada");
  }

  function alternarFiltroCondominio() {
    setMostrarFiltroCondominio((v: boolean) => !v);
    setMostrarFiltros(false);
  }

  function alternarFiltros() {
    setMostrarFiltros((v: boolean) => !v);
    setMostrarFiltroCondominio(false);
  }

  const mostrarPainelFiltros = mostrarFiltros || mostrarFiltroCondominio;

  return (
    <div className="min-h-screen pb-10">
      <header className="relative overflow-hidden border-b bg-surface">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            backgroundImage: "url(./padrao.jpg)",
            backgroundSize: "cover",
            backgroundPosition: "center",
            backgroundRepeat: "no-repeat",
          }}
        />
        <div className="relative z-10 mx-auto flex max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6 sm:py-12">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="flex items-center gap-2 text-sm font-semibold">
                <span className="flex size-7 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                  <Building2 className="size-4" aria-hidden />
                </span>
                Triagem do Síndico
              </p>
              <h1 className="mt-4 text-3xl font-bold leading-tight sm:text-5xl">Olá, {nomeSindico}!</h1>
              <p className="mt-1 text-base text-muted-foreground sm:text-lg">
                Você tem{" "}
                <strong className="font-semibold text-destructive">
                  {contagemUrgente} {contagemUrgente === 1 ? "urgente" : "urgentes"}
                </strong>{" "}
                esperando.
              </p>
            </div>
            <MenuSindico />
          </div>

          <div className="flex items-start justify-center gap-8">
            <ColarMensagemDialog aoSalvar={atualizarAposSalvar} />
            <AprovacaoLote />
            <div className="flex flex-col items-center gap-1">
              <Button
                variant="outline"
                size="icon"
                aria-label="Atualizar"
                className="size-14 rounded-2xl bg-card shadow-sm"
                onClick={() => void fila.refetch()}
                disabled={fila.isFetching}
              >
                <RefreshCw className={cn("size-6", fila.isFetching && "animate-spin")} aria-hidden />
              </Button>
              <span className="text-xs font-medium text-muted-foreground">Atualizar</span>
            </div>
          </div>

          {/* Linha 3: abas */}
          <nav
            role="tablist"
            aria-label="Status"
            className="mx-auto flex w-full max-w-2xl rounded-full bg-muted p-1.5 sm:w-auto"
          >
            {STATUS.map((s) => {
              const ativo = s.id === aba;
              const label = s.id === "nova" ? "Novo" : s.label;
              return (
                <button
                  key={s.id}
                  role="tab"
                  aria-selected={ativo}
                  onClick={() => set({ aba: s.id === "nova" ? undefined : s.id })}
                  className={cn(
                    "flex flex-1 items-center justify-center rounded-full px-4 py-2.5 text-base font-medium transition-colors sm:flex-none sm:px-8",
                    ativo
                      ? "bg-card text-foreground shadow-card"
                      : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  {label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto flex max-w-6xl flex-col gap-4 px-4 pt-4 sm:px-6 sm:pt-6">
        {fila.isError && <p role="status">{fila.error.message}</p>}

        <section className="rounded-2xl border bg-card p-4 shadow-card sm:p-5">
          <div className="flex items-center justify-between gap-3">
            <p className="flex items-center gap-2 text-sm font-semibold">
              <Ticket className="size-5" aria-hidden />
              {lista.length} {lista.length === 1 ? "chamado" : "chamados"}
            </p>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="icon"
                aria-label="Filtrar por condomínio"
                aria-pressed={mostrarFiltroCondominio}
                onClick={alternarFiltroCondominio}
                className={cn(mostrarFiltroCondominio && "border-primary bg-primary/10 text-primary")}
              >
                <Building2 className="size-5" aria-hidden />
              </Button>
              <Button
                variant="outline"
                size="icon"
                aria-label="Filtros"
                aria-pressed={mostrarFiltros}
                onClick={alternarFiltros}
                className={cn(mostrarFiltros && "border-primary bg-primary/10 text-primary")}
              >
                <Filter className="size-5" aria-hidden />
              </Button>
            </div>
          </div>

          {mostrarPainelFiltros && (
            <div className="mt-4">
              <FilterBar
                condominios={condominios}
                condominio={condominio}
                prioridade={prioridade}
                onCondominio={(v) => set({ condominio: v })}
                onPrioridade={(v) => set({ prioridade: v })}
                onLimpar={limpar}
              />
            </div>
          )}

          {fila.isPending && <p role="status" className="mt-4">Buscando ocorrências…</p>}

          {!fila.isPending && !fila.isError && (lista.length === 0 ? (
            <div className="mt-4">
              <EmptyState titulo={abaInfo.vazio} filtrosAtivos={filtrosAtivos} onLimpar={limpar} />
            </div>
          ) : (
            <>
              <ul className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {itens.map((o) => (
                  <li key={o.id}>
                    <CartaoOcorrencia ocorrencia={o} demonstracao={false} />
                  </li>
                ))}
              </ul>
              <footer className="pt-4">
                <Paginacao
                  pagina={pagina}
                  totalPaginas={totalPaginas}
                  onChange={(p) => {
                    navigate({ search: (prev) => ({ ...prev, pagina: p > 1 ? p : undefined }) });
                    window.scrollTo({ top: 0, behavior: "smooth" });
                  }}
                />
              </footer>
            </>
          ))}
        </section>
      </main>
    </div>
  );
}