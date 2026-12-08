import { useNavigate } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { sair } from "@/lib/auth";
import { IconePorta } from "@/components/identidade";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function MenuSindico() {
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
        <button
          type="button"
          aria-label="Sair da conta"
          className="flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-lg border bg-card text-primary transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring data-[state=open]:bg-accent"
        >
          <IconePorta className="size-[22px]" />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-0 rounded-lg p-1 shadow-[0_6px_18px_rgba(27,36,48,0.10)]">
        <DropdownMenuItem
          onSelect={() => void encerrar()}
          className="cursor-pointer rounded-md px-[22px] py-3 text-[15px] font-semibold text-destructive focus:bg-urgente-soft focus:text-destructive"
        >
          Sair
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
