import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { sugerirEAprovarPalavraRisco } from "@/lib/palavras-sugeridas-api";

export function SugerirPalavraRiscoDialog({
  open,
  aoFechar,
  condominioId,
  condominioNome,
}: {
  open: boolean;
  aoFechar: () => void;
  condominioId: string;
  condominioNome?: string | undefined;
}) {
  const [palavra, setPalavra] = useState("");
  const [salvando, setSalvando] = useState(false);

  function fechar() {
    setPalavra("");
    setSalvando(false);
    aoFechar();
  }

  async function confirmar() {
    if (!palavra.trim() || salvando) return;
    setSalvando(true);
    try {
      await sugerirEAprovarPalavraRisco(condominioId, palavra);
      toast.success(`"${palavra.trim().toLowerCase()}" virou palavra sempre-urgente em ${condominioNome ?? "este condomínio"}.`);
      fechar();
    } catch {
      toast.error("Não foi possível salvar a palavra. Tente novamente.");
      setSalvando(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={(aberto) => { if (!aberto) fechar(); }}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Virar palavra sempre-urgente?</DialogTitle>
          <DialogDescription>
            Da próxima vez que “{palavra.trim() || "…"}” aparecer em uma ocorrência de {condominioNome ?? "este condomínio"}, ela já entra como urgente.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-2">
          <Label htmlFor="palavra-risco">Palavra</Label>
          <Input
            id="palavra-risco"
            value={palavra}
            onChange={(e) => setPalavra(e.target.value)}
            placeholder="Ex.: infiltração"
            maxLength={80}
            autoFocus
            onKeyDown={(e) => { if (e.key === "Enter") void confirmar(); }}
          />
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={fechar} disabled={salvando}>
            Agora não
          </Button>
          <Button onClick={() => void confirmar()} disabled={!palavra.trim() || salvando}>
            {salvando ? "Salvando…" : "Sim, sempre urgente"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}