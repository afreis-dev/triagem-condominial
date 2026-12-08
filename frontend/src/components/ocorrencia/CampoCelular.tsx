import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { mascaraCelular } from "@/lib/chamado";
import { ErroCampo, campoErro } from "./Secao";

/** Campo do celular que recebe pelo WhatsApp o aviso do delegar. */
export function CampoCelular({ valor, erro, desabilitado, aoMudar }: {
  valor: string;
  erro?: string | undefined;
  desabilitado?: boolean;
  aoMudar: (valor: string) => void;
}) {
  return (
    <div className="mt-4">
      <Label htmlFor="celular-responsavel" className={erro ? "text-destructive" : undefined}>
        Telefone de quem vai resolver <span className="text-destructive">*</span>
      </Label>
      <Input
        id="celular-responsavel"
        type="tel"
        inputMode="numeric"
        autoComplete="off"
        placeholder="(19) 91234-5678"
        value={valor}
        disabled={desabilitado}
        aria-required
        aria-invalid={Boolean(erro)}
        aria-describedby="celular-responsavel-dica"
        onChange={(e) => aoMudar(mascaraCelular(e.target.value))}
        className={`mt-1.5 h-12 rounded-lg bg-surface px-3.5 text-base md:text-base ${campoErro}`}
      />
      <p id="celular-responsavel-dica" className="mt-1.5 text-[13px] text-muted-foreground">
        O aviso sai pelo WhatsApp assim que você confirmar.
      </p>
      {erro && <ErroCampo>{erro}</ErroCampo>}
    </div>
  );
}
