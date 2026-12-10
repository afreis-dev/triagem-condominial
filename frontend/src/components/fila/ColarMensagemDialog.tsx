import { useCallback, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ClipboardPaste } from "lucide-react";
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
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { mascaraCelular } from "@/lib/chamado";
import { buscarCondominiosDaCarteira, salvarMensagemColada } from "@/lib/colar-mensagem-api";

type FormInserir = {
  condominio: string;
  texto: string;
  nome: string;
  celular: string;
};

const FORM_VAZIO: FormInserir = {
  condominio: "",
  texto: "",
  nome: "",
  celular: "",
};

const LIMITE_TEXTO = 2000;

export function ColarMensagemDialog({ aoSalvar }: { aoSalvar: () => void }) {
  const [aberto, setAberto] = useState(false);
  const [form, setForm] = useState<FormInserir>(FORM_VAZIO);
  const [erro, setErro] = useState("");

  const condominios = useQuery({
    queryKey: ["condominios-da-carteira"],
    queryFn: ({ signal }) => buscarCondominiosDaCarteira(signal),
    enabled: aberto,
    retry: false,
  });

  const fechar = useCallback(() => {
    setForm(FORM_VAZIO);
    setErro("");
    setAberto(false);
  }, []);

  const salvar = useMutation({
    mutationFn: salvarMensagemColada,
    onSuccess: () => {
      fechar();
      aoSalvar();
    },
    onError: (falha) => {
      setErro(falha instanceof Error ? falha.message : "Não foi possível salvar a ocorrência.");
    },
  });

  function atualizarCampo<K extends keyof FormInserir>(chave: K, valor: FormInserir[K]) {
    setForm((anterior) => ({ ...anterior, [chave]: valor }));
    setErro("");
  }

  function validar(): string | null {
    if (!form.condominio) return "Escolha o condomínio";
    if (!form.texto.trim()) return "Descreva a ocorrência";
    if (Array.from(form.texto).length > LIMITE_TEXTO) return "A descrição deve ter no máximo 2000 caracteres";
    return null;
  }

  function enviar(e: React.FormEvent) {
    e.preventDefault();
    if (salvar.isPending) return;
    const erroValidacao = validar();
    if (erroValidacao) return setErro(erroValidacao);
    setErro("");
    salvar.mutate({
      condominioId: Number(form.condominio),
      descricao: form.texto,
      nome: form.nome,
      celular: form.celular,
    });
  }

  const salvando = salvar.isPending;

  return (
    <Dialog open={aberto} onOpenChange={(proximo) => (proximo ? setAberto(true) : fechar())}>
      <div className="flex flex-col items-center gap-1">
        <DialogTrigger asChild>
          <Button variant="outline" size="icon" aria-label="Inserir" className="size-14 rounded-2xl bg-card shadow-sm">
            <ClipboardPaste className="size-6" aria-hidden />
          </Button>
        </DialogTrigger>
        <span className="text-xs font-medium text-muted-foreground">Inserir</span>
      </div>


      <DialogContent className="max-h-[calc(100dvh-2rem)] max-w-[calc(100%-2rem)] overflow-y-auto rounded-xl sm:max-w-lg">
        <form onSubmit={enviar} className="grid gap-4">
          <DialogHeader className="text-left">
            <DialogTitle>Colar mensagem do WhatsApp</DialogTitle>
            <DialogDescription>
              Escolha o condomínio e cole o texto. A ocorrência entra na fila como Nova.
            </DialogDescription>
          </DialogHeader>

          <Campo id="condo-msg" label="Condomínio" obrigatorio>
            <select
              id="condo-msg"
              className="h-10 min-w-0 rounded-md border bg-background px-3 text-sm max-md:h-11 max-md:text-base"
              value={form.condominio}
              onChange={(e) => atualizarCampo("condominio", e.target.value)}
              disabled={salvando || condominios.isFetching}
              aria-required="true"
            >
              <option value="">
                {condominios.isFetching ? "Carregando condomínios…" : "Selecione o condomínio"}
              </option>
              {condominios.data?.map((c) => (
                <option key={c.id} value={c.id}>{c.nome}</option>
              ))}
            </select>
            {condominios.isError && <p role="alert">{condominios.error.message}</p>}
            {condominios.data?.length === 0 && <p className="text-sm">Nenhum condomínio na carteira.</p>}
          </Campo>

          <Campo id="texto-msg" label="Mensagem" obrigatorio>
            <Textarea
              id="texto-msg"
              value={form.texto}
              onChange={(e) => atualizarCampo("texto", e.target.value)}
              disabled={salvando}
              aria-required="true"
              rows={7}
              placeholder="[09:41] Maria (apto 204): Bom dia! Está saindo água do teto da garagem..."
              className="resize-none font-mono"
            />
          </Campo>

          <Campo id="nome-msg" label="Nome (opcional)">
            <Input
              id="nome-msg"
              value={form.nome}
              onChange={(e) => atualizarCampo("nome", e.target.value)}
              disabled={salvando}
            />
          </Campo>

          <Campo id="celular-msg" label="Celular (opcional)">
            <Input
              id="celular-msg"
              type="tel"
              autoComplete="tel-national"
              placeholder="(11) 91234-5678"
              value={form.celular}
              onChange={(e) => atualizarCampo("celular", mascaraCelular(e.target.value))}
              disabled={salvando}
            />
          </Campo>

          {erro && <p role="alert" className="text-sm text-destructive">{erro}</p>}

          <DialogFooter className="sticky -bottom-6 -mb-6 flex-row gap-2 bg-background pb-6 max-md:pt-2 sm:justify-end">
            <Button type="button" variant="outline" className="flex-1 sm:flex-none" disabled={salvando} onClick={fechar}>
              Cancelar
            </Button>
            <Button type="submit" className="flex-1 sm:flex-none" disabled={salvando}>
              {salvando ? "Salvando…" : "Salvar"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Campo({
  id,
  label,
  obrigatorio,
  children,
}: {
  id: string;
  label: string;
  obrigatorio?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div className="grid gap-2">
      <Label htmlFor={id}>
        {label} {obrigatorio && <span aria-hidden="true" className="text-destructive">*</span>}
      </Label>
      {children}
    </div>
  );
}