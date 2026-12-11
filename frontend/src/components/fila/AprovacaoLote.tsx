import { useCallback, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ListChecks } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  aprovarLote,
  buscarParaAprovacao,
  desfazerLote,
  responsavelDoLote,
  type OcorrenciaParaAprovacao,
} from "@/lib/aprovacao-lote-api";
import { chaveFila } from "@/lib/fila-api";
import { PriorityBadge } from "./PriorityBadge";

const DEZ_SEGUNDOS = 10_000;
const CHAVE_APROVACAO = ["para-aprovacao"] as const;

type LoteAprovado = {
  ids: number[];
  expiraEm: number;
};

export function AprovacaoLote() {
  const [aberto, setAberto] = useState(false);
  const [desmarcados, setDesmarcados] = useState<number[]>([]);
  const [lotes, setLotes] = useState<LoteAprovado[]>([]);
  const queryClient = useQueryClient();

  const removerLote = useCallback((lote: LoteAprovado) => {
    setLotes((anteriores) => anteriores.filter((item) => item !== lote));
  }, []);

  const atualizar = useCallback(
    (ids: number[]) => {
      void queryClient.invalidateQueries({ queryKey: chaveFila() });
      void queryClient.invalidateQueries({ queryKey: CHAVE_APROVACAO });
      for (const id of ids) {
        void queryClient.invalidateQueries({ queryKey: ["ocorrencia", String(id)] });
        void queryClient.invalidateQueries({ queryKey: ["historico", id] });
      }
    },
    [queryClient],
  );

  const lista = useQuery({
    queryKey: CHAVE_APROVACAO,
    queryFn: ({ signal }) => buscarParaAprovacao(signal),
    enabled: aberto,
    retry: false,
  });

  const aprovacao = useMutation({
    mutationFn: aprovarLote,
    onSuccess: (ids) => {
      setLotes((anteriores) => [...anteriores, { ids, expiraEm: Date.now() + DEZ_SEGUNDOS }]);
      setAberto(false);
      atualizar(ids);
    },
    onError: () => atualizar([]),
  });

  const ocorrencias = lista.data ?? [];
  const selecionados = ocorrencias
    .filter((o) => !desmarcados.includes(o.id))
    .map((o) => o.id);

  function alternarDialog(proximo: boolean) {
    if (aprovacao.isPending) return;
    if (proximo) {
      setDesmarcados([]);
      aprovacao.reset();
    }
    setAberto(proximo);
  }

  function alternarOcorrencia(id: number, marcada: boolean) {
    setDesmarcados((ids) =>
      marcada ? ids.filter((item) => item !== id) : [...ids, id],
    );
  }

  function selecionarTudo() {
    setDesmarcados([]);
  }

  function limparTudo() {
    setDesmarcados(ocorrencias.map((o) => o.id));
  }

  const carregando = lista.isPending;
  const mostrarLista = ocorrencias.length > 0;

  return (
    <>
      <Dialog open={aberto} onOpenChange={alternarDialog}>
        <div className="flex flex-col items-center gap-1">
          <DialogTrigger asChild>
            <Button size="icon" aria-label="Aprovar" className="relative size-14 rounded-2xl shadow-sm">
              <ListChecks className="size-6" aria-hidden />
              {ocorrencias.length > 0 && (
                <span className="absolute -right-1 -top-1 flex size-5 items-center justify-center rounded-full bg-white text- font-bold text-primary shadow">
                  {ocorrencias.length}
                </span>
              )}
            </Button>
          </DialogTrigger>
          <span className="text-xs font-medium text-muted-foreground">Aprovar</span>
        </div>

        <DialogContent className="flex max-h- max-w-xl flex-col max-md:bottom-0 max-md:top-auto max-md:translate-y-0 max-md:rounded-t-xl max-md:p-4">
          <DialogHeader className="max-md:pr-8 max-md:text-left">
            <DialogTitle>Aprovar</DialogTitle>
            <DialogDescription>
              Revise as sugestões e desmarque as ocorrências que deseja manter abertas.
            </DialogDescription>
          </DialogHeader>

          {carregando && <p role="status">Buscando ocorrências…</p>}

          {lista.isError && (
            <div>
              <p role="alert">{lista.error.message}</p>
              <Button variant="outline" onClick={() => void lista.refetch()}>
                Tentar novamente
              </Button>
            </div>
          )}

          {lista.isSuccess && ocorrencias.length === 0 && (
            <p>Nenhuma ocorrência disponível para aprovação.</p>
          )}

          {mostrarLista && (
            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={aprovacao.isPending || selecionados.length === ocorrencias.length}
                onClick={selecionarTudo}
              >
                Selecionar tudo
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={aprovacao.isPending || !selecionados.length}
                onClick={limparTudo}
              >
                Limpar tudo
              </Button>
            </div>
          )}

          {mostrarLista && (
            <ul className="min-h-0 divide-y overflow-y-auto wrap-anywhere md:max-h-">
              {ocorrencias.map((o) => (
                <ItemAprovacao
                  key={o.id}
                  ocorrencia={o}
                  selecionada={!desmarcados.includes(o.id)}
                  desabilitada={aprovacao.isPending}
                  onAlternar={alternarOcorrencia}
                />
              ))}
            </ul>
          )}

          {aprovacao.isError && <p role="alert">{aprovacao.error.message}</p>}

          <DialogFooter className="max-md:flex-row max-md:gap-2 max-md:space-x-0 max-md:*:h-12 max-md:*:flex-1">
            <Button variant="outline" disabled={aprovacao.isPending} onClick={() => alternarDialog(false)}>
              Cancelar
            </Button>
            <Button
              disabled={!lista.isSuccess || aprovacao.isPending || !selecionados.length}
              onClick={() => aprovacao.mutate(selecionados)}
            >
              {aprovacao.isPending ? "Aprovando…" : `Aprovar (${selecionados.length})`}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <div className="fixed bottom-4 right-4 z-30 flex max-w-[calc(100%-2rem)] flex-col gap-2 max-md:bottom-22">
        {lotes.map((lote) => (
          <AvisoLote
            key={lote.ids.join(",")}
            lote={lote}
            aoDesfazer={() => atualizar(lote.ids)}
            removerLote={removerLote}
          />
        ))}
      </div>
    </>
  );
}

function ItemAprovacao({
  ocorrencia: o,
  selecionada,
  desabilitada,
  onAlternar,
}: {
  ocorrencia: OcorrenciaParaAprovacao;
  selecionada: boolean;
  desabilitada: boolean;
  onAlternar: (id: number, marcada: boolean) => void;
}) {
  return (
    <li>
      <label className="flex items-start gap-3 px-1 py-2">
        <input
          type="checkbox"
          className="mt-1 size-4 shrink-0 accent-primary max-md:mt-0.5 max-md:size-5"
          aria-label={o.descricao}
          checked={selecionada}
          disabled={desabilitada}
          onChange={(evento) => onAlternar(o.id, evento.currentTarget.checked)}
        />
        <span className="min-w-0 space-y-1">
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <PriorityBadge prioridade={o.prioridade} />
            <span className="font-medium">{o.descricao}</span>
          </span>
          <span className="block text-sm">
            {o.condominio} · {responsavelDoLote(o)}
          </span>
          <span className="block text-sm text-muted-foreground">
            {o.motivo ?? "Justificativa não informada"}
          </span>
        </span>
      </label>
    </li>
  );
}

function AvisoLote({
  lote,
  aoDesfazer,
  removerLote,
}: {
  lote: LoteAprovado;
  aoDesfazer: () => void;
  removerLote: (lote: LoteAprovado) => void;
}) {
  const desfazer = useMutation({ mutationFn: () => desfazerLote(lote.ids) });

  useEffect(() => {
    const timer = window.setTimeout(
      () => removerLote(lote),
      Math.max(0, lote.expiraEm - Date.now()),
    );
    return () => window.clearTimeout(timer);
  }, [lote, removerLote]);

  async function desfazerAprovacao() {
    if (desfazer.isPending || Date.now() >= lote.expiraEm) return;
    try {
      await desfazer.mutateAsync();
      aoDesfazer();
      removerLote(lote);
    } catch (erro) {
      toast.error(erro instanceof Error ? erro.message : "Não foi possível desfazer a aprovação.");
    }
  }

  const quantidade = lote.ids.length;

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-md border bg-background px-3 py-2 text-sm shadow-lg">
      <span role="status">
        {quantidade === 1 ? "1 ocorrência delegada" : `${quantidade} ocorrências delegadas`}
      </span>
      <span aria-hidden>·</span>
      <Button size="sm" variant="ghost" disabled={desfazer.isPending} onClick={() => void desfazerAprovacao()}>
        Desfazer
      </Button>
    </div>
  );
}