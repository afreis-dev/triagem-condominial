import { createFileRoute } from "@tanstack/react-router";
import { useMemo } from "react";
import { toast } from "sonner";
import { AuthGuard } from "@/components/AuthGuard";
import { MenuSindico } from "@/components/MenuSindico";
import { IconeAtualizar, IconeChamados, IconeLogo } from "@/components/identidade";
import { useSindico } from "@/components/sindico-context";
import { AcaoDaFaixa } from "@/components/fila/AcaoDaFaixa";
import { AprovacaoLote } from "@/components/fila/AprovacaoLote";
import { ColarMensagemDialog } from "@/components/fila/ColarMensagemDialog";
import { CartaoOcorrencia } from "@/components/fila/CartaoOcorrencia";
import { EmptyState } from "@/components/fila/EmptyState";
import { FiltroCondominio, FiltroPrioridade, FiltrosAtivos } from "@/components/fila/FiltrosDaFila";
import { Paginacao } from "@/components/fila/Paginacao";
import { contarParaAprovacao } from "@/lib/aprovacao-lote-api";
import {
  PRIORIDADES,
  STATUS,
  contarPorPrioridade,
  filtrarOcorrencias,
  labelPrioridade,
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
      { title: "Fila de ocorrências — Triagem do Síndico" },
      {
        name: "description",
        content: "Fila de ocorrências dos condomínios por status, prioridade e condomínio.",
      },
      { property: "og:title", content: "Fila de ocorrências — Triagem do Síndico" },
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

function FilaPage() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const nome = useSindico()?.nome;
  const fila = useFilaApi();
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

  const urgentes = useMemo(
    () =>
      todas.filter((o) => o.status === "nova" && !o.semClassificacao && o.prioridade === "urgente").length,
    [todas],
  );
  const paraAprovar = useMemo(() => contarParaAprovacao(todas), [todas]);
  const contagem = useMemo(
    () => contarPorPrioridade(filtrarOcorrencias(todas, { status: aba, condominio })),
    [todas, aba, condominio],
  );
  const lista = useMemo(
    () => filtrarOcorrencias(todas, { status: aba, condominio, prioridade }),
    [todas, aba, condominio, prioridade],
  );
  const { itens, pagina, totalPaginas } = paginar(lista, search.pagina ?? 1);
  const abaInfo = STATUS.find((s) => s.id === aba)!;
  const condominioEscolhido = condominios.find((c) => c.id === condominio)?.nome;
  const filtros = [
    ...(condominio ? [{ rotulo: condominioEscolhido ?? condominio, aoRemover: () => set({ condominio: undefined }) }] : []),
    ...(prioridade ? [{ rotulo: labelPrioridade(prioridade), aoRemover: () => set({ prioridade: undefined }) }] : []),
  ];
  const limpar = () => set({ condominio: undefined, prioridade: undefined });

  function atualizarAposSalvar() {
    void fila.refetch();
    void navigate({ search: { aba: "nova" }, replace: true });
    toast.success("Ocorrência criada");
  }

  return (
    <div className="min-h-screen">
      <header className="padrao border-b bg-background">
        <div className="mx-auto flex max-w-7xl flex-col gap-[22px] px-5 pb-6 pt-5 md:gap-6 md:px-8 md:pb-7">
          <div className="flex items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-2.5 md:gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground md:size-10 md:rounded-[11px]">
                <IconeLogo className="size-5 md:size-[22px]" />
              </span>
              <p className="truncate text-[15px] font-semibold text-primary md:text-[17px]">Triagem do Síndico</p>
            </div>
            <MenuSindico />
          </div>
          <div className="flex flex-col gap-[22px] md:flex-row md:flex-wrap md:items-end md:justify-between md:gap-6">
            <div className="min-w-0">
              <h1 className="text-[26px] font-semibold leading-tight wrap-anywhere md:text-[32px]">
                {nome ? `Olá, ${nome}!` : "Olá!"}
              </h1>
              {fila.data ? (
                <p className="mt-1.5 text-[15px] text-subtexto md:text-base">
                  {urgentes === 0 ? (
                    "Nenhuma urgente esperando."
                  ) : (
                    <>
                      Você tem{" "}
                      <strong className="font-semibold text-destructive">
                        {urgentes} {urgentes === 1 ? "urgente" : "urgentes"}
                      </strong>{" "}
                      esperando.
                    </>
                  )}
                </p>
              ) : (
                fila.isPending && <p className="mt-1.5 text-[15px] text-subtexto md:text-base">Carregando a fila…</p>
              )}
            </div>
            <div role="group" aria-label="Ações da fila" className="grid grid-cols-3 gap-2.5 md:flex md:flex-wrap">
              <ColarMensagemDialog aoSalvar={atualizarAposSalvar} />
              <AprovacaoLote pendentes={fila.data ? paraAprovar : undefined} />
              <AcaoDaFaixa
                icone={<IconeAtualizar className={fila.isFetching ? "animate-spin" : undefined} />}
                rotulo="Atualizar"
                soIconeNoComputador
                onClick={() => void fila.refetch()}
                disabled={fila.isFetching}
              />
            </div>
          </div>
        </div>
      </header>

      <main className="mx-auto flex max-w-7xl flex-col gap-4 px-4 pb-7 pt-5 md:gap-5 md:px-8 md:pb-10 md:pt-6">
        <nav
          role="tablist"
          aria-label="Status"
          className="grid w-full grid-cols-3 gap-1 self-center rounded-[14px] bg-trilho p-1 md:max-w-[480px]"
        >
          {STATUS.map((s) => {
            const ativo = s.id === aba;
            return (
              <button
                key={s.id}
                type="button"
                role="tab"
                aria-selected={ativo}
                onClick={() => set({ aba: s.id === "nova" ? undefined : s.id })}
                className={cn(
                  "h-11 min-w-0 cursor-pointer rounded-md px-1 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring max-[359px]:text-[13px]",
                  ativo ? "bg-card font-semibold text-primary shadow-card" : "text-muted-foreground hover:text-foreground",
                )}
              >
                {s.label}
              </button>
            );
          })}
        </nav>
        {fila.isFetching && !fila.isPending && (
          <p role="status" className="sr-only">
            Buscando ocorrências…
          </p>
        )}

        <section aria-labelledby="titulo-da-lista" className="overflow-hidden rounded-2xl border bg-card">
          <div className="flex items-center justify-between gap-3 border-b border-linha py-3 pl-4 pr-3">
            <h2 id="titulo-da-lista" className="flex min-w-0 items-center gap-2.5 text-[15px] font-semibold">
              <IconeChamados className="size-[22px] shrink-0 text-primary" />
              {fila.data ? `${lista.length} ${lista.length === 1 ? "ocorrência" : "ocorrências"}` : "Ocorrências"}
            </h2>
            <div className="flex gap-2">
              <FiltroCondominio
                condominios={condominios}
                valor={condominio}
                aoMudar={(v) => set({ condominio: v })}
              />
              <FiltroPrioridade contagem={contagem} valor={prioridade} aoMudar={(v) => set({ prioridade: v })} />
            </div>
          </div>
          <FiltrosAtivos className="border-b border-linha px-4 py-2.5" filtros={filtros} aoLimpar={limpar} />
          {fila.isError && (
            <p role="alert" className="border-b border-linha bg-urgente-soft px-4 py-3 text-sm text-urgente-texto">
              {fila.error.message}
            </p>
          )}
          {fila.isPending ? (
            <p role="status" className="px-4 py-14 text-center text-sm text-muted-foreground">
              Buscando ocorrências…
            </p>
          ) : (
            fila.data &&
            (lista.length === 0 ? (
              <EmptyState titulo={abaInfo.vazio} filtrosAtivos={filtros.length > 0} />
            ) : (
              <ul className="flex flex-col gap-2.5 p-3 md:grid md:grid-cols-[repeat(auto-fill,minmax(300px,1fr))] md:gap-3 md:p-4">
                {itens.map((o) => (
                  <li key={o.id}>
                    <CartaoOcorrencia ocorrencia={o} demonstracao={false} />
                  </li>
                ))}
              </ul>
            ))
          )}
        </section>

        {totalPaginas > 1 && (
          <Paginacao
            pagina={pagina}
            totalPaginas={totalPaginas}
            onChange={(p) => {
              navigate({ search: (prev) => ({ ...prev, pagina: p > 1 ? p : undefined }) });
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
          />
        )}
      </main>
    </div>
  );
}
