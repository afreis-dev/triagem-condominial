import { IconeChamados } from "@/components/identidade";

export function EmptyState({ titulo, filtrosAtivos }: { titulo: string; filtrosAtivos: boolean }) {
  return (
    <div className="padrao flex flex-col items-center bg-background px-6 py-14 text-center">
      <div className="flex size-14 items-center justify-center rounded-[18px] border bg-card text-primary">
        <IconeChamados className="size-6" />
      </div>
      <p className="mt-4 text-base font-semibold">{titulo}</p>
      <p className="mt-1 max-w-xs text-sm text-subtexto">
        {filtrosAtivos
          ? "Nada corresponde aos filtros escolhidos."
          : "Quando chegar uma nova mensagem, ela aparece aqui."}
      </p>
    </div>
  );
}
