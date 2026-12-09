import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState, type FormEvent } from "react";
import { Building2, Eye, EyeOff } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CHAVE_SINDICO, entrar } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export const Route = createFileRoute("/login")({
  validateSearch: (search): { ocorrenciaId?: string } => {
    const id = search["ocorrenciaId"];
    return typeof id === "string" && /^\d+$/.test(id) ? { ocorrenciaId: id } : {};
  },
  component: LoginPage,
});

type FormLogin = {
  identificador: string;
  senha: string;
};

type ErrosLogin = {
  identificador?: string | undefined;
  senha?: string | undefined;
};

const FORM_VAZIO: FormLogin = {
  identificador: "",
  senha: "",
};

function LoginPage() {
  const navigate = useNavigate();
  const { ocorrenciaId } = Route.useSearch();
  const queryClient = useQueryClient();
  const [form, setForm] = useState<FormLogin>(FORM_VAZIO);
  const [mostrarSenha, setMostrarSenha] = useState(false);
  const [errosCampos, setErrosCampos] = useState<ErrosLogin>({});
  const [erro, setErro] = useState("");

  const login = useMutation({
    mutationFn: ({ identificador, senha }: FormLogin) => entrar(identificador, senha),
    onSuccess: async (sindico) => {
      queryClient.clear();
      queryClient.setQueryData(CHAVE_SINDICO, sindico);
      await navigate({ to: "/fila", search: {} } as never);
    },
    onError: (falha) => {
      setErro(falha instanceof Error ? falha.message : "Erro ao realizar login.");
    },
  });

  function atualizarCampo<K extends keyof FormLogin>(chave: K, valor: FormLogin[K]) {
    setForm((anterior) => ({ ...anterior, [chave]: valor }));
    setErrosCampos((anterior) => ({ ...anterior, [chave]: undefined }));
    setErro("");
  }

  function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setErro("");
    const erros: ErrosLogin = {
      identificador: form.identificador.trim() ? undefined : "Informe o e-mail ou celular.",
      senha: form.senha ? undefined : "Informe a senha.",
    };
    setErrosCampos(erros);
    if (erros.identificador || erros.senha) return;

    setCarregando(true);

    try {
      const sindico = await entrar(identificador.trim(), senha);
      queryClient.clear();
      queryClient.setQueryData(CHAVE_SINDICO, sindico);
      if (ocorrenciaId) {
        await navigate({ to: "/ocorrencia/$id", params: { id: ocorrenciaId } });
      } else {
        await navigate({ to: "/fila", search: {} });
      }
    } catch (erro) {
      setErro(erro instanceof Error ? erro.message : "Erro ao realizar login.");
    } finally {
      setCarregando(false);
    }
=======
    login.mutate({ identificador: form.identificador.trim(), senha: form.senha });
>>>>>>> Stashed changes
  }

  const carregando = login.isPending;

  return (
    <div className="relative min-h-screen w-full overflow-hidden bg-background">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          backgroundImage: "url(/padrao.jpg)",
            backgroundSize: "auto",
            backgroundPosition: "center",
            backgroundRepeat: "repeat",
        }}
      />

      <main className="relative z-10 flex min-h-screen flex-col items-center justify-center gap-6 px-4 py-10">
        <div className="flex items-center gap-3">
          <span className="flex size-12 items-center justify-center rounded-2xl bg-primary text-primary-foreground">
            <Building2 className="size-6" aria-hidden />
          </span>
          <span className="text-left leading-none">
            <span className="block text-xs font-medium uppercase tracking-[0.25em] text-muted-foreground">
              Triagem do
            </span>
            <span className="block text-3xl font-bold text-primary">Síndico</span>
          </span>
        </div>

        <form
          onSubmit={enviar}
          noValidate
          className="w-full max-w-md space-y-5 rounded-2xl border bg-card p-6 shadow-card sm:p-8"
        >
          <div>
            <h1 className="text-2xl font-bold">Entrar no painel</h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Suas ocorrências, de todos os condomínios, num lugar só.
            </p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="identificador">E-mail ou celular</Label>
            <Input
              id="identificador"
              type="text"
              autoComplete="username"
              placeholder="ana@exemplo.com.br"
              value={form.identificador}
              onChange={(e) => atualizarCampo("identificador", e.target.value)}
              aria-invalid={Boolean(errosCampos.identificador)}
              aria-describedby={errosCampos.identificador ? "identificador-erro" : undefined}
              className="h-12 rounded-xl shadow-sm"
            />
            {errosCampos.identificador && (
              <p id="identificador-erro" className="text-sm text-destructive">
                {errosCampos.identificador}
              </p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="senha">Senha</Label>
            <div className="relative">
              <Input
                id="senha"
                type={mostrarSenha ? "text" : "password"}
                autoComplete="current-password"
                value={form.senha}
                onChange={(e) => atualizarCampo("senha", e.target.value)}
                aria-invalid={Boolean(errosCampos.senha)}
                aria-describedby={errosCampos.senha ? "senha-erro" : undefined}
                className="h-12 rounded-xl pr-10 shadow-sm"
              />
              <button
                type="button"
                onClick={() => setMostrarSenha((atual) => !atual)}
                aria-label={mostrarSenha ? "Ocultar senha" : "Mostrar senha"}
                aria-pressed={mostrarSenha}
                className="absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-r-xl text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              >
                {mostrarSenha ? <EyeOff aria-hidden="true" size={18} /> : <Eye aria-hidden="true" size={18} />}
              </button>
            </div>
            {errosCampos.senha && (
              <p id="senha-erro" className="text-sm text-destructive">
                {errosCampos.senha}
              </p>
            )}
          </div>

          <a
            href="#"
            onClick={(evento) => evento.preventDefault()}
            className="inline-block text-sm text-primary underline-offset-4 hover:underline"
          >
            Esqueci minha senha
          </a>

          {erro && (
            <p role="alert" className="text-sm text-destructive">
              {erro}
            </p>
          )}

          <Button className="h-12 w-full rounded-xl text-base" type="submit" disabled={carregando}>
            {carregando ? "Entrando..." : "Entrar"}
          </Button>
        </form>
      </main>
    </div>
  );
}