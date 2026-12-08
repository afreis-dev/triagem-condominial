import {
  formatarDataHora,
  historicoOrdenado,
  type Ocorrencia,
} from "@/lib/ocorrencias";
import { Button } from "@/components/ui/button";
import { Secao } from "./Secao";

type HistoricoProps = {
  ocorrencia: Ocorrencia;
  carregando?: boolean;
  erro?: boolean;
  aoTentarNovamente?: () => void;
};

export function Historico({
  ocorrencia,
  carregando = false,
  erro = false,
  aoTentarNovamente,
}: HistoricoProps) {
  const eventos = historicoOrdenado(ocorrencia);

  return (
    <Secao titulo="Histórico">
      {carregando ? (
        <p role="status" className="text-sm text-muted-foreground">
          Carregando histórico…
        </p>
      ) : erro ? (
        <div role="alert" className="grid justify-items-start gap-2">
          <p className="text-sm text-muted-foreground">
            Não foi possível consultar o histórico.
          </p>
          <Button
            variant="outline"
            size="sm"
            onClick={aoTentarNovamente}
          >
            Tentar novamente
          </Button>
        </div>
      ) : eventos.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          Nenhum registro no histórico.
        </p>
      ) : (
        <ol className="grid gap-3">
          {eventos.map((e, i) => {
            const { data, hora } = formatarDataHora(e.quando);

            return (
              <li
                key={`${e.quando}-${i}`}
                className="border-l-2 border-linha pl-3 text-sm leading-normal last:border-primary"
              >
                <p className="font-mono text-xs text-muted-foreground">
                  <time dateTime={e.quando}>
                    {data} · {hora}
                  </time>{" "}
                  · <span className="font-sans">{e.autor}</span>
                </p>
                <p className="mt-0.5 font-medium">
                  {e.acao}
                </p>
                {e.motivo && (
                  <p className="mt-0.5 text-subtexto">
                    {e.motivo}
                  </p>
                )}
                {e.rebaixouTravada && (
                  <p className="mt-0.5 font-semibold text-urgente">Prioridade travada rebaixada</p>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </Secao>
  );
}
