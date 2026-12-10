import { useNavigate } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import { DoorOpen } from "lucide-react";
import { toast } from "sonner";
import { sair } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useSindico } from "./sindico-context";

export function MenuSindico() {
  const nome = useSindico()?.nome ?? "Síndico";
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  async function encerrar() {
    try {
      await sair();
      queryClient.clear();
      await navigate({ to: "/login" });
    } catch (erro) {
      toast.error(erro instanceof Error ? erro.message : "Não foi possível sair.");
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="outline"
          size="icon"
          aria-label="Menu do síndico"
          title={nome}
          className="shrink-0"
        >
          <DoorOpen className="size-5" aria-hidden />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuLabel>{nome}</DropdownMenuLabel>
        <DropdownMenuItem onSelect={() => void encerrar()}>Sair</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}