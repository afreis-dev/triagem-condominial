import { useState } from "react";
import { flushSync } from "react-dom";
import { Link, createFileRoute } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import { CheckCheck } from "lucide-react";
import { toast } from "sonner";
import { AuthGuard } from "@/components/AuthGuard";
import { BarraPolegar, NoPolegar } from "@/components/BarraPolegar";
import { IconeCondominio, IconeLigar, IconeVoltar } from "@/components/identidade";
import { DecisaoSecao } from "@/components/ocorrencia/DecisaoSecao";
import { Historico } from "@/components/ocorrencia/Historico";
import { PrioridadeSecao } from "@/components/ocorrencia/PrioridadeSecao";
import { Secao } from "@/components/ocorrencia/Secao";
import { PriorityBadge, SemClassificacaoBadge } from "@/components/fila/PriorityBadge";
import { Button } from "@/components/ui/button";
import { useIsMobile } from "@/hooks/use-mobile";
import { chaveFila, useConclusaoApi, useOcorrenciaApi } from "@/lib/fila-api";
import type { ContatoResponsavel } from "@/lib/h11-api";
import {
  PAPEIS_RESPONSAVEL,
  STATUS,
  concluirOcorrencia,
  formatarDataHora,
  formatarTelefone,
  montarLinkAvisoWhatsapp,
  nomeCondominio,
  podeConcluir,
  porQueEstaAqui,
  tempoDecorrido,
  type Ocorrencia,
} from "@/lib/ocorrencias";
import { atualizarOcorrencia, useOcorrencias } from "@/lib/ocorrencias-store";
import { useHistoricoApi } from "@/lib/historico-api";
import { mostrarSecao } from "@/lib/utils";

export const Route = createFileRoute("/ocorrencia/$id")({
  head: ({ params }) => ({
    meta: [
      { title: `Ocorrência #${params.id} — Triagem do Síndico` },
      { name: "description", content: `Detalhes, prioridade e histórico da ocorrência #${params.id}.` },
      { property: "og:title", content: `Ocorrência #${params.id} — Triagem do Síndico` },
      { property: "og:description", content: `Detalhes da ocorrência #${params.id}.` },
      { property: "og:type", content: "article" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: OcorrenciaProtegida,
});

function OcorrenciaProtegida() {
  const { id } = Route.useParams();
  return (
    <AuthGuard>
      <BarraPolegar>
        <OcorrenciaPage key={id} />
      </BarraPolegar>
    </AuthGuard>
  );
}

function OcorrenciaPage() {
  const { id } = Route.useParams();
  const navigate = Route.useNavigate();
  const demonstracao = id.startsWith("demo-");
  const detalhe = useOcorrenciaApi(id, !demonstracao);
  const ocorrenciasDemo = useOcorrencias();
  const conclusao = useConclusaoApi();
  const queryClient = useQueryClient();
  const celular = useIsMobile();
  const [decidindo, setDecidindo] = useState(false);
  const [delegacao, setDelegacao] = useState<{ contato?: ContatoResponsavel | null | undefined }>();
  const o = demonstracao ? ocorrenciasDemo.find((x) => `demo-${x.id}` === id) : detalhe.data;
  const historico = useHistoricoApi(Number(id), !demonstracao && Boolean(o));

  if (!demonstracao && detalhe.isPending) {
    return <p role="status" className="py-10 text-center text-muted-foreground">Carregando ocorrência…</p>;
  }

  if (!o || (!demonstracao && detalhe.isError)) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-10 text-center">
        <p className="text-muted-foreground">
          {!demonstracao && detalhe.isError
            ? "Não foi possível consultar a ocorrência."
            : "Ocorrência não encontrada."}
        </p>
        <Button asChild variant="outline" className="mt-4">
          <Link to="/fila">Voltar para a fila</Link>
        </Button>
      </div>
    );
  }

  const status = STATUS.find((s) => s.id === o.status)?.label;
  const condominio = o.condominioNome ?? nomeCondominio(o.condominioId);
  const relator = o.relator;
  const entrada = o.criadaEm ? formatarDataHora(o.criadaEm) : undefined;
  const contato = detalhe.data?.contatoResponsavel ?? delegacao?.contato;
  const linkAvisoWhatsapp = contato?.temCelular
    ? montarLinkAvisoWhatsapp({
        celular: contato.celular,
        condominio,
        local: o.local,
        descricao: o.descricao,
        protocolo: o.protocolo,
      })
    : null;

  async function concluir(ocorrencia: Ocorrencia) {
    if (!podeConcluir(ocorrencia) || conclusao.isPending) return;
    try {
      if (demonstracao) {
        atualizarOcorrencia(ocorrencia.id, (x) => concluirOcorrencia(x, new Date().toISOString()));
      } else {
        await conclusao.mutateAsync(ocorrencia.id);
      }
    } catch (erro) {
      toast.error(erro instanceof Error ? erro.message : "Não foi possível concluir a ocorrência.");
      return;
    }
    toast.success(demonstracao ? "Ocorrência de demonstração concluída" : "Ocorrência concluída");
    await navigate({ to: "/fila", search: { aba: "concluida" } });
  }

  return (
    <div className="min-h-screen">
      <header className="padrao border-b border-linha-verde bg-accent">
        <div className="mx-auto flex max-w-3xl flex-col gap-4 px-5 pb-[22px] pt-4 md:px-8">
          <div className="flex items-center gap-3">
            <Link
              to="/fila"
              aria-label="Voltar para a fila"
              className="flex size-11 shrink-0 items-center justify-center rounded-lg border border-linha-verde bg-card text-primary transition-colors hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <IconeVoltar className="size-5" />
            </Link>
            <p className="flex min-w-0 flex-1 items-center gap-2 text-[15px] font-semibold text-primary">
              <IconeCondominio className="size-5 shrink-0" />
              <span className="truncate">{condominio}</span>
            </p>
            {podeConcluir(o) && (
              <NoPolegar ativo={!delegacao}>
                <Button
                  variant={celular && linkAvisoWhatsapp ? "outline" : "default"}
                  className="h-11 shrink-0 rounded-lg px-4"
                  disabled={conclusao.isPending}
                  onClick={() => void concluir(o)}
                >
                  <CheckCheck />
                  {conclusao.isPending ? "Concluindo…" : "Concluir"}
                </Button>
              </NoPolegar>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {o.semClassificacao ? (
              <SemClassificacaoBadge className="bg-card" />
            ) : (
              <PriorityBadge prioridade={o.prioridade} />
            )}
            {o.status !== "nova" && (
              <span className="rounded-full bg-card px-2.5 py-1 text-xs font-semibold text-primary">{status}</span>
            )}
            <span className="font-mono text-xs text-subtexto">
              {o.protocolo} · {tempoDecorrido(o.minutosAtras)}
            </span>
          </div>
          <h1 className="line-clamp-4 text-[22px] font-semibold leading-[1.3] wrap-anywhere">{o.titulo}</h1>
        </div>
      </header>

      <main className="mx-auto grid max-w-3xl grid-cols-1 gap-3 px-4 pb-12 pt-4 wrap-anywhere max-md:pb-28 md:px-8 md:pt-6">
        {demonstracao && <p role="status">Ocorrência de demonstração</p>}

        <Secao titulo="Por que está aqui">
          <ul className="grid gap-2.5">
            {porQueEstaAqui(o).map((r, i) => (
              <li key={`${i}-${r.decisao}`} className="text-[15px] leading-normal">
                <strong className="font-semibold">{r.decisao}</strong> porque {r.motivo}
              </li>
            ))}
          </ul>
          {(o.travada || o.fonte) && (
            <div className="mt-3 grid gap-1 text-[13px] text-muted-foreground">
              {o.travada && <p>Travada pela palavra de risco. Para baixar, é preciso dar o motivo.</p>}
              {o.fonte && <p>{o.fonte === "ia" ? "Sugerido pelo sistema (IA)" : "Classificado por regras"}</p>}
            </div>
          )}
        </Secao>

        <Secao titulo="Quem avisou">
          <div className="grid gap-3">
            <p className="whitespace-pre-line text-[15px] leading-normal">“{o.descricao}”</p>
            <p className="text-[13px] text-muted-foreground">
              Onde fica: <span className="text-foreground">{o.local ?? "Não informado"}</span>
              {entrada && (
                <>
                  {" "}· Chegou em{" "}
                  <time dateTime={o.criadaEm}>
                    {entrada.data} às {entrada.hora}
                  </time>
                </>
              )}
            </p>
            <div className="flex items-center justify-between gap-3 rounded-lg bg-background py-2.5 pl-3.5 pr-2.5">
              <div className="min-w-0">
                <p className="text-[15px] font-semibold">
                  {relator ? `${relator.nome} · ${relator.perfil}` : "Nome não informado"}
                  {relator?.apartamento && ` · Apto ${relator.apartamento}`}
                </p>
                <p className="mt-0.5 text-[13px] text-muted-foreground">
                  Via {o.origem}
                  {relator?.celular ? ` · ${formatarTelefone(relator.celular)}` : " · Telefone não informado"}
                </p>
              </div>
              {relator?.celular && (
                <Button asChild className="h-11 shrink-0 rounded-lg px-4 font-semibold">
                  <a href={`tel:+55${relator.celular}`}>
                    <IconeLigar />
                    Ligar
                  </a>
                </Button>
              )}
            </div>
          </div>
        </Secao>

        <PrioridadeSecao
          key={id}
          ocorrencia={o}
          demonstracao={demonstracao}
          naBarra={o.status === "nova" && !decidindo && !delegacao}
          aoConfirmar={() => {
            flushSync(() => setDecidindo(true));
            if (celular) mostrarSecao("decisao");
          }}
        />

        {demonstracao && o.status !== "concluida" && (
          <DecisaoSecao ocorrencia={o} aoEscolher={() => setDecidindo(true)} />
        )}
        {!demonstracao && o.status === "nova" && !delegacao && (
          <DecisaoSecao
            idReal={String(o.id)}
            aoEscolher={() => setDecidindo(true)}
            aoRegistrar={(tipo, contato) => {
              void queryClient.invalidateQueries({ queryKey: chaveFila() });
              void queryClient.invalidateQueries({ queryKey: ["historico", o.id] });
              if (tipo === "delegar") {
                setDelegacao({ contato });
                void queryClient.invalidateQueries({ queryKey: ["ocorrencia", id], exact: true });
                return;
              }
              void navigate({ to: "/fila", search: { aba: "andamento" } });
            }}
          />
        )}
        {(delegacao || contato) && o.status !== "concluida" && (
          <Secao titulo="Delegação registrada">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              {contato && (
                <div className="text-[15px]">
                  <p>Delegada para <strong>{PAPEIS_RESPONSAVEL.get(contato.papel) ?? contato.papel}</strong></p>
                  {contato.temCelular && (
                    <p className="text-[13px] text-muted-foreground">{contato.celular}</p>
                  )}
                </div>
              )}
              {linkAvisoWhatsapp ? (
                <NoPolegar>
                  <Button asChild className="h-11 rounded-lg px-4 font-semibold">
                    <a href={linkAvisoWhatsapp} target="_blank" rel="noopener noreferrer">
                      <svg aria-hidden="true" viewBox="0 0 24 24" fill="currentColor">
                        <path d="M12.04 2a9.91 9.91 0 0 0-8.59 14.85L2 22l5.27-1.38A9.96 9.96 0 1 0 12.04 2Zm0 18.24a8.26 8.26 0 0 1-4.21-1.15l-.3-.18-3.13.82.84-3.05-.2-.31a8.28 8.28 0 1 1 7 3.87Zm4.54-6.18c-.25-.12-1.47-.72-1.7-.81-.23-.08-.4-.12-.56.13-.17.24-.65.81-.8.98-.14.16-.29.18-.54.06-.25-.13-1.05-.39-2-1.24-.74-.66-1.24-1.47-1.38-1.72-.15-.25-.02-.38.11-.51.11-.11.25-.29.37-.44.13-.14.17-.25.25-.42.08-.16.04-.31-.02-.44-.06-.12-.56-1.35-.77-1.84-.2-.49-.41-.42-.56-.43h-.48c-.16 0-.43.06-.66.31-.23.25-.87.85-.87 2.08 0 1.22.89 2.41 1.02 2.57.12.17 1.75 2.68 4.24 3.75.59.26 1.05.41 1.41.52.6.19 1.14.17 1.57.1.48-.07 1.47-.6 1.68-1.18.21-.58.21-1.08.15-1.19-.06-.1-.23-.16-.48-.29Z" />
                      </svg>
                      Avisar pelo WhatsApp
                    </a>
                  </Button>
                </NoPolegar>
              ) : (
                <p role="status" className="text-sm text-muted-foreground">
                  {contato?.temCelular === false
                    ? "O responsável não tem celular cadastrado."
                    : "O celular do responsável não está disponível para aviso pelo WhatsApp."}
                </p>
              )}
            </div>
          </Secao>
        )}

        {demonstracao ? (
          <Historico ocorrencia={o} />
        ) : (
          <Historico
            ocorrencia={{
              ...o,
              historico: historico.data ?? [],
            }}
            carregando={historico.isPending}
            erro={historico.isError}
            aoTentarNovamente={() => void historico.refetch()}
          />
        )}
      </main>
    </div>
  );
}
