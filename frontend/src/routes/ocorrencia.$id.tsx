import { useState } from "react";
import { flushSync } from "react-dom";
import { Link, createFileRoute } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CheckCheck,
  FileText,
  Lightbulb,
  MessageCircle,
  Phone,
  UserRound,
} from "lucide-react";
import { toast } from "sonner";
import { AuthGuard } from "@/components/AuthGuard";
import { BarraPolegar, NoPolegar } from "@/components/BarraPolegar";
import { MenuSindico } from "@/components/MenuSindico";
import { DecisaoSecao } from "@/components/ocorrencia/DecisaoSecao";
import { Historico } from "@/components/ocorrencia/Historico";
import { PrioridadeSecao } from "@/components/ocorrencia/PrioridadeSecao";
import { Secao } from "@/components/ocorrencia/Secao";
import { PriorityBadge } from "@/components/fila/PriorityBadge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { useIsMobile } from "@/hooks/use-mobile";
import { chaveFila, useConclusaoApi, useOcorrenciaApi } from "@/lib/fila-api";
import type { ContatoResponsavel } from "@/lib/h11-api";
import {
  PAPEIS_RESPONSAVEL,
  STATUS,
  concluirOcorrencia,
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
      { title: `Ocorrência #${params.id} — Painel do Síndico` },
      { name: "description", content: `Detalhes, prioridade e histórico da ocorrência #${params.id}.` },
      { property: "og:title", content: `Ocorrência #${params.id} — Painel do Síndico` },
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
  const [confirmarConclusao, setConfirmarConclusao] = useState(false);
  const [notaConclusao, setNotaConclusao] = useState("");
  const o = demonstracao ? ocorrenciasDemo.find((x) => `demo-${x.id}` === id) : detalhe.data;
  const historico = useHistoricoApi(Number(id), !demonstracao && Boolean(o));

  if (!demonstracao && detalhe.isPending) {
    return <p role="status" className="py-10 text-center">Carregando ocorrência…</p>;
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
  const relator = o.relator;
  const contato = detalhe.data?.contatoResponsavel ?? delegacao?.contato;
  const linkAvisoWhatsapp = contato?.temCelular
    ? montarLinkAvisoWhatsapp({
      celular: contato.celular,
      condominio: o.condominioNome ?? nomeCondominio(o.condominioId),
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
        await conclusao.mutateAsync({ id: ocorrencia.id, nota: notaConclusao.trim() });
      }
    } catch (erro) {
      toast.error(erro instanceof Error ? erro.message : "Não foi possível concluir a ocorrência.");
      return;
    }
    toast.success(demonstracao ? "Ocorrência de demonstração concluída" : "Ocorrência concluída");
    setConfirmarConclusao(false);
    await navigate({ to: "/fila", search: { aba: "concluida" } });
  }

  return (
    <div className="min-h-screen pb-12 max-md:pb-24">
      <header className="relative overflow-hidden border-b bg-surface">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            backgroundImage: "url(/padrao.jpg)",
            backgroundSize: "cover",
            backgroundPosition: "center",
            backgroundRepeat: "no-repeat",
          }}
        />
        <div className="relative z-10 mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Button asChild variant="outline" size="icon" aria-label="Voltar para a fila">
              <Link to="/fila">
                <ArrowLeft className="size-4" aria-hidden />
              </Link>
            </Button>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">
                {o.condominioNome ?? nomeCondominio(o.condominioId)}
              </p>
              <p className="font-mono text-xs text-muted-foreground">{o.protocolo}</p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <PriorityBadge prioridade={o.prioridade} />
            {podeConcluir(o) && (
              <NoPolegar ativo={!delegacao}>
                <Button
                  variant={celular && linkAvisoWhatsapp ? "outline" : "default"}
                  className="h-10 shrink-0"
                  disabled={conclusao.isPending}
                  onClick={() => setConfirmarConclusao(true)}
                >
                  <CheckCheck />
                  {conclusao.isPending ? "Concluindo…" : "Concluir"}
                </Button>
              </NoPolegar>
            )}
            <MenuSindico />
          </div>
        </div>
      </header>

      <Dialog open={confirmarConclusao} onOpenChange={setConfirmarConclusao}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Concluir ocorrência</DialogTitle>
            <DialogDescription>O morador receberá um aviso de resolução pelo WhatsApp. Você pode informar o que foi feito.</DialogDescription>
          </DialogHeader>
          <label htmlFor="nota-conclusao" className="text-sm font-medium">O que foi feito? (opcional)</label>
          <Textarea id="nota-conclusao" maxLength={500} value={notaConclusao} onChange={(evento) => setNotaConclusao(evento.target.value)} />
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmarConclusao(false)} disabled={conclusao.isPending}>Cancelar</Button>
            <Button onClick={() => void concluir(o)} disabled={conclusao.isPending}>{conclusao.isPending ? "Concluindo…" : "Confirmar conclusão"}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <main className="mx-auto grid max-w-3xl grid-cols-1 gap-3 px-4 pt-4 wrap-anywhere sm:gap-4 sm:px-6 sm:pt-6">
        {demonstracao && <p role="status">Ocorrência de demonstração</p>}
        <div>
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <span className="rounded-full bg-muted px-2.5 py-0.5 font-medium">{status}</span>
            <span className="font-mono">Aberta {tempoDecorrido(o.minutosAtras)}</span>
          </div>
          <h1 className="mt-2 text-xl font-semibold leading-snug sm:text-2xl">{o.titulo}</h1>
        </div>

        <Secao titulo="Por que está aqui" icone={<Lightbulb className="size-4" />}>
          {o.fonte && (
            <p className="mb-2 text-sm font-medium text-muted-foreground">
              {o.fonte === "ia" ? "Sugerido pelo sistema (IA)" : "Classificado por regras"}
            </p>
          )}
          <ul className="grid gap-1.5 text-sm">
            {porQueEstaAqui(o).map((r) => (
              <li key={r} className="flex gap-2">
                <span aria-hidden className="mt-2 size-1.5 shrink-0 rounded-full bg-primary" />
                {r}
              </li>
            ))}
          </ul>
        </Secao>

        <Secao titulo="Descrição" icone={<FileText className="size-4" />}>
          <p className="whitespace-pre-line text-[15px] leading-relaxed">{o.descricao}</p>
          <div className="mt-4 grid gap-3 border-t pt-4 sm:grid-cols-2">
            {relator && (
              <div className="flex items-start gap-2.5">
                <UserRound className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
                <div className="min-w-0 text-sm">
                  <p className="font-semibold">{relator.nome}</p>
                  <p className="text-muted-foreground">
                    {relator.perfil}
                    {relator.apartamento && ` · Apto ${relator.apartamento}`}
                  </p>
                </div>
              </div>
            )}
            <div className="flex items-start gap-2.5">
              <MessageCircle className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
              <p className="text-sm">
                <span className="text-muted-foreground">Origem: </span>
                <span className="font-semibold">{o.origem}</span>
              </p>
            </div>
            <p className="text-sm">
              <span className="text-muted-foreground">Onde fica: </span>
              {o.local ?? "Não informado"}
            </p>
            {o.criadaEm && (
              <p className="text-sm">
                <span className="text-muted-foreground">Hora de entrada: </span>
                <time dateTime={o.criadaEm}>
                  {new Intl.DateTimeFormat("pt-BR", {
                    dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo",
                  }).format(new Date(o.criadaEm))}
                </time>
              </p>
            )}
          </div>
          {relator?.celular ? (
            <div className="mt-3 flex items-center justify-between gap-3 rounded-lg bg-muted px-3 py-2">
              <span className="font-mono text-sm">{formatarTelefone(relator.celular)}</span>
              <Button asChild size="sm" className="h-9">
                <a href={`tel:+55${relator.celular}`}>
                  <Phone />
                  Ligar
                </a>
              </Button>
            </div>
          ) : (
            relator && <p className="mt-3 text-sm text-muted-foreground">Telefone não informado.</p>
          )}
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
          <Secao titulo="Delegação registrada" icone={<MessageCircle className="size-4" />}>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              {contato && (
                <div className="text-sm">
                  <p>Delegada para <strong>{PAPEIS_RESPONSAVEL.get(contato.papel) ?? contato.papel}</strong></p>
                  {contato.temCelular && (
                    <p className="text-muted-foreground">{contato.celular}</p>
                  )}
                </div>
              )}
              {linkAvisoWhatsapp ? (
                <NoPolegar>
                  <Button asChild>
                    <a href={linkAvisoWhatsapp} target="_blank" rel="noopener noreferrer">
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
