import { useEffect, useState } from "react";
import { flushSync } from "react-dom";
import { ptBR } from "date-fns/locale";
import { CalendarDays, CalendarIcon, ListChecks, UserRound, Users } from "lucide-react";
import { toast } from "sonner";
import { NoPolegar } from "@/components/BarraPolegar";
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { Label } from "@/components/ui/label";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useIsMobile } from "@/hooks/use-mobile";
import {
  aplicarDecisao,
  dataLocalISO,
  descreverDecisao,
  formatarData,
  validarDecisao,
  type ErrosDecisao,
  type RascunhoDecisao,
  type Ocorrencia,
  type Responsavel,
  type TipoDecisao,
} from "@/lib/ocorrencias";
import { atualizarOcorrencia } from "@/lib/ocorrencias-store";
import { celularParaCampo, erroCelular } from "@/lib/celular-responsavel";
import { buscarResponsaveis, registrarAcao, type ContatoResponsavel } from "@/lib/h11-api";
import { cn, mostrarSecao } from "@/lib/utils";
import { ErroCampo, Secao, campoErro } from "./Secao";
import { CampoCelular } from "./CampoCelular";

const OPCOES: { id: TipoDecisao; label: string; icone: typeof Users }[] = [
  { id: "delegar", label: "Delegar", icone: Users },
  { id: "agendar", label: "Agendar", icone: CalendarDays },
  { id: "eu_mesmo", label: "Eu mesmo cuido", icone: UserRound },
];

const RESPONSAVEIS: Responsavel[] = ["Zelador", "Portaria"];

function paraData(iso: string): Date {
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(a!, m! - 1, d!);
}

type PropsDecisao = { aoEscolher?: () => void } & (
  | { ocorrencia: Ocorrencia; idReal?: never; aoRegistrar?: never }
  | { ocorrencia?: never; idReal: string; aoRegistrar: (tipo: TipoDecisao, contato?: ContatoResponsavel | null) => void }
);

export function DecisaoSecao({ ocorrencia, idReal, aoRegistrar, aoEscolher }: PropsDecisao) {
  const [tipo, setTipo] = useState<TipoDecisao | undefined>(undefined);
  const [responsavel, setResponsavel] = useState<string>();
  const [data, setData] = useState<string | undefined>(undefined);
  const [nota, setNota] = useState("");
  const [tentou, setTentou] = useState(false);
  const [calendarioAberto, setCalendarioAberto] = useState(false);
  const [responsaveisReais, setResponsaveisReais] = useState<string[]>();
  const [celularesCadastrados, setCelularesCadastrados] = useState<Record<string, string | null>>();
  const [celularesDigitados, setCelularesDigitados] = useState<Record<string, string>>({});
  const [erroResponsaveis, setErroResponsaveis] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [erroEnvio, setErroEnvio] = useState<string>();
  const celular = useIsMobile();
  const responsaveis = idReal ? responsaveisReais : RESPONSAVEIS;

  useEffect(() => {
    if (!idReal || tipo !== "delegar") return;
    const controller = new AbortController();
    buscarResponsaveis(idReal, controller.signal)
      .then((dados) => {
        if (controller.signal.aborted) return;
        const delegaveis = dados.responsaveis.filter(
          (papel) => !["sindico", "síndico"].includes(papel.trim().toLowerCase()),
        );
        setResponsaveisReais(delegaveis);
        setCelularesCadastrados(dados.celulares);
        setResponsavel(
          dados.responsavelSugerido && delegaveis.includes(dados.responsavelSugerido)
            ? dados.responsavelSugerido
            : undefined,
        );
      })
      .catch(() => {
        if (!controller.signal.aborted) setErroResponsaveis(true);
      });
    return () => controller.abort();
  }, [idReal, tipo]);

  const pedeCelular = Boolean(idReal && tipo === "delegar" && responsavel && celularesCadastrados);
  const celularDoAviso = responsavel
    ? celularesDigitados[responsavel] ?? celularParaCampo(celularesCadastrados?.[responsavel])
    : "";
  const erroDoCelular = pedeCelular ? erroCelular(celularDoAviso) : undefined;

  const rascunho: RascunhoDecisao = { tipo, responsavel: responsavel as Responsavel | undefined, data, nota };
  const todos: ErrosDecisao = {
    ...validarDecisao(rascunho, dataLocalISO(new Date())),
    ...(erroDoCelular ? { celular: erroDoCelular } : {}),
  };
  // Past dates are flagged as soon as they are picked; other errors after a submit attempt.
  const erros: ErrosDecisao = tentou ? todos : data && todos.data ? { data: todos.data } : {};

  function escolher(novo: TipoDecisao) {
    if (idReal && novo !== tipo) {
      setResponsavel(undefined);
      setResponsaveisReais(undefined);
      setErroResponsaveis(false);
    }
    setTipo(novo);
    setErroEnvio(undefined);
    aoEscolher?.();
  }

  async function confirmar() {
    setTentou(true);
    setErroEnvio(undefined);
    if (enviando) return;
    if (Object.keys(todos).length > 0 || !tipo) return mostrarSecao("decisao");
    if (idReal) {
      setEnviando(true);
      try {
        const contato = pedeCelular
          ? await registrarAcao(idReal, tipo, nota, responsavel, data, celularDoAviso)
          : await registrarAcao(idReal, tipo, nota, responsavel, data);
        toast.success("Decisão registrada");
        aoRegistrar(tipo, contato);
      } catch (erro) {
        flushSync(() => setErroEnvio(erro instanceof Error ? erro.message : "Não foi possível registrar a decisão."));
        mostrarSecao("decisao");
      } finally {
        setEnviando(false);
      }
      return;
    }
    if (!ocorrencia) return;
    atualizarOcorrencia(ocorrencia.id, (o) =>
      aplicarDecisao(o, { tipo, responsavel: rascunho.responsavel, data, nota }, new Date().toISOString()),
    );
    toast.success("Decisão confirmada", { description: "Ocorrência movida para Em andamento." });
    setTipo(undefined);
    setResponsavel(undefined);
    setData(undefined);
    setNota("");
    setTentou(false);
  }

  return (
    <Secao
      id="decisao"
      titulo="O que você vai fazer"
      icone={<ListChecks className="size-4" />}
      className="scroll-mb-24 scroll-mt-20"
    >
      {ocorrencia?.decisao && (
        <p className="mb-3 rounded-lg bg-secondary px-3 py-2 text-sm text-secondary-foreground">
          Decisão atual: <span className="font-semibold">{descreverDecisao(ocorrencia.decisao)}</span>
        </p>
      )}

      <div role="radiogroup" aria-label="O que você vai fazer" className="grid grid-cols-3 gap-2">
        {OPCOES.map((op) => {
          const ativo = tipo === op.id;
          const Icone = op.icone;
          return (
            <button
              key={op.id}
              type="button"
              role="radio"
              aria-checked={ativo}
              disabled={enviando}
              onClick={() => escolher(op.id)}
              className={cn(
                "flex min-h-16 flex-col items-center justify-center gap-1 rounded-lg border px-1 py-2 text-center text-[13px] font-semibold leading-tight transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                ativo
                  ? "border-primary bg-accent text-accent-foreground ring-1 ring-primary"
                  : "bg-surface text-muted-foreground hover:text-foreground",
                tentou && erros.tipo && "border-destructive",
              )}
            >
              <Icone className="size-5" aria-hidden />
              {op.label}
            </button>
          );
        })}
      </div>
      {erros.tipo && <ErroCampo>{erros.tipo}</ErroCampo>}

      <div className="mt-4 grid gap-4">
        {tipo === "delegar" && (
          <div>
            <Label htmlFor="responsavel" className={erros.responsavel ? "text-destructive" : undefined}>
              Delegar para <span className="text-destructive">*</span>
            </Label>
            <Select value={responsavel ?? ""} onValueChange={setResponsavel} disabled={enviando || !responsaveis?.length}>
              <SelectTrigger
                id="responsavel"
                aria-invalid={Boolean(erros.responsavel)}
                className={`mt-1.5 h-11 bg-card ${campoErro}`}
              >
                <SelectValue placeholder="Escolha o responsável" />
              </SelectTrigger>
              <SelectContent>
                {responsaveis?.map((r) => (
                  <SelectItem key={r} value={r}>
                    {r}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {idReal && !responsaveis && !erroResponsaveis && (
              <p role="status">Carregando responsáveis…</p>
            )}
            {erroResponsaveis && <ErroCampo>Não foi possível buscar os responsáveis.</ErroCampo>}
            {responsaveis?.length === 0 && <ErroCampo>Nenhum responsável cadastrado.</ErroCampo>}
            {erros.responsavel && <ErroCampo>{erros.responsavel}</ErroCampo>}
            {pedeCelular && (
              <CampoCelular
                valor={celularDoAviso}
                erro={erros.celular}
                desabilitado={enviando}
                aoMudar={(valor) => setCelularesDigitados((atuais) => ({ ...atuais, [responsavel!]: valor }))}
              />
            )}
          </div>
        )}

        {tipo === "agendar" && (
          <div>
            <Label htmlFor="data-agendada" className={erros.data ? "text-destructive" : undefined}>
              Data <span className="text-destructive">*</span>
            </Label>
            <Popover open={calendarioAberto} onOpenChange={setCalendarioAberto}>
              <PopoverTrigger asChild>
                <Button
                  id="data-agendada"
                  variant="outline"
                  aria-invalid={Boolean(erros.data)}
                  className={cn(
                    "mt-1.5 h-11 w-full justify-start bg-card font-normal",
                    !data && "text-muted-foreground",
                    campoErro,
                  )}
                >
                  <CalendarIcon />
                  {data ? formatarData(data) : "Escolha uma data"}
                </Button>
              </PopoverTrigger>
              <PopoverContent className="w-auto p-0" align="start">
                <Calendar
                  mode="single"
                  locale={ptBR}
                  selected={data ? paraData(data) : undefined}
                  onSelect={(d) => {
                    setData(d ? dataLocalISO(d) : undefined);
                    setCalendarioAberto(false);
                  }}
                  modifiers={{ passado: { before: new Date() } }}
                  modifiersClassNames={{ passado: "opacity-40 line-through" }}
                  initialFocus
                  className="pointer-events-auto p-3 max-md:min-[360px]:[--cell-size:2.5rem]"
                />
              </PopoverContent>
            </Popover>
            {erros.data && <ErroCampo>{idReal && !data ? "Escolha a data do agendamento" : erros.data}</ErroCampo>}
          </div>
        )}

        <div>
          <Label htmlFor="nota-decisao">Nota (opcional)</Label>
          <Textarea
            id="nota-decisao"
            rows={3}
            maxLength={500}
            value={nota}
            onChange={(e) => setNota(e.target.value)}
            placeholder="Ex.: técnico confirmado para a tarde"
            className="mt-1.5 resize-none bg-card"
          />
        </div>

        {erroEnvio && <ErroCampo>{erroEnvio}</ErroCampo>}
        <NoPolegar>
          {celular && !tipo ? (
            <Button
              key="delegar"
              variant="outline"
              className="only:bg-primary only:text-primary-foreground"
              onClick={() => {
                flushSync(() => escolher("delegar"));
                mostrarSecao("decisao");
              }}
            >
              <Users aria-hidden />
              Delegar
            </Button>
          ) : (
            <Button key="confirmar" size="lg" className="h-12 w-full text-base" onClick={confirmar} disabled={enviando || (tipo === "delegar" && !responsaveis?.length)}>
              Confirmar decisão
            </Button>
          )}
        </NoPolegar>
      </div>
    </Secao>
  );
}
