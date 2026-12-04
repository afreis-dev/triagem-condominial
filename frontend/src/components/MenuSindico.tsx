import { useNavigate } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import { UserRound } from "lucide-react";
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
        <Button variant="outline" className="shrink-0 max-md:size-11 md:max-w-44">
          <UserRound className="md:hidden" aria-hidden />
          <span className="truncate max-md:sr-only">{nome}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuLabel className="md:hidden">{nome}</DropdownMenuLabel>
        <DropdownMenuItem onSelect={() => void encerrar()}>Sair</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
