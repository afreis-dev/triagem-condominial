import { useQuery } from "@tanstack/react-query";
import { type EventoHistorico, type Prioridade } from "./ocorrencias";
import { requisitarAutenticado } from "./auth";

export type RegistroDecisao = {
  id: number;
  ocorrenciaId: number;
  tipo:
    | "entrada"
    | "prioridade_confirmada"
    | "prioridade_alterada"
    | "acao"
    | "conclusao"
    | "aprovacao_lote"
    | "desfazer_aprovacao_lote"
    | "aviso_enviado"
    | "aviso_falhou";
  quemDecidiu: "sistema" | "sindico";
  origem: string | null;
  prioridadeSugerida: Prioridade | null;
  prioridadeFinal: Prioridade | null;
  motivo: string | null;
  acao: string | null;
  responsavel: string | null;
  dataAgendada: string | null;
  nota: string | null;
  rebaixouTravada: boolean;
  dataHora: string;
};

const PRIORIDADES: Record<Prioridade, string> = {
  urgente: "Urgente",
  alta: "Alta",
  normal: "Normal",
  baixa: "Baixa",
};

const RESPONSAVEIS: Record<string, string> = {
  zelador: "Zelador",
  portaria: "Portaria",
  sindico: "Síndico",
};

const ORIGENS: Record<string, string> = {
  morador: "Morador",
  proprietario: "Proprietário",
  funcionario: "Funcionário",
  whatsapp_sindico: "WhatsApp",
};

export function mapearRegistro(registro: RegistroDecisao): EventoHistorico {
  const sugerida = registro.prioridadeSugerida ? PRIORIDADES[registro.prioridadeSugerida] : null;

  const final = registro.prioridadeFinal ? PRIORIDADES[registro.prioridadeFinal] : null;

  const responsavel = registro.responsavel
    ? (RESPONSAVEIS[registro.responsavel] ?? registro.responsavel)
    : null;

  let acao: string;
  const detalhes: string[] = [];

  switch (registro.tipo) {
    case "entrada":
      acao = registro.origem
        ? `Recebida via ${ORIGENS[registro.origem] ?? registro.origem}`
        : "Ocorrência recebida";

      if (sugerida) {
        detalhes.push(`Prioridade sugerida: ${sugerida}`);
      }
      break;

    case "prioridade_confirmada":
      acao = "Prioridade confirmada";
      if (final) detalhes.push(`Prioridade: ${final}`);
      break;

    case "prioridade_alterada":
      acao = "Prioridade alterada";
      if (sugerida && final) {
        detalhes.push(`${sugerida} → ${final}`);
      }
      break;

    case "acao":
      if (registro.acao === "delegar") {
        acao = responsavel ? `Delegada para ${responsavel}` : "Ocorrência delegada";
      } else if (registro.acao === "agendar") {
        acao = "Ocorrência agendada";

        if (registro.dataAgendada) {
          detalhes.push(`Data: ${registro.dataAgendada.split("-").reverse().join("/")}`);
        }
      } else if (registro.acao === "eu_mesmo") {
        acao = "Síndico assumiu a ocorrência";
      } else {
        acao = "Ação registrada";
      }
      break;

    case "conclusao":
      acao = "Ocorrência concluída";
      break;

    case "aprovacao_lote":
      acao = "Aprovada em lote";
      if (final) detalhes.push(`Prioridade: ${final}`);
      if (responsavel) detalhes.push(`Responsável: ${responsavel}`);
      break;

    case "desfazer_aprovacao_lote":
      acao = "Aprovação em lote desfeita pelo síndico";
      break;

    case "aviso_enviado":
      acao = responsavel ? `Aviso enviado para ${responsavel}` : "Aviso enviado";
      break;

    case "aviso_falhou":
      acao = responsavel ? `Aviso não enviado para ${responsavel}` : "Aviso não enviado";
      break;
  }

  if (registro.motivo) detalhes.push(registro.motivo);
  if (registro.nota) detalhes.push(registro.nota);

  return {
    quando: registro.dataHora,
    autor: registro.quemDecidiu === "sistema" ? "Sistema" : "Síndico",
    acao,
    motivo: detalhes.length ? detalhes.join(" · ") : undefined,
    rebaixouTravada: registro.rebaixouTravada,
  };
}

export function useHistoricoApi(id: number, habilitada = true) {
  return useQuery({
    queryKey: ["historico", id],
    enabled: habilitada,
    retry: false,
    queryFn: async ({ signal }) => {
      const resposta = await requisitarAutenticado(`/api/ocorrencias/${id}/decisoes`, {
        signal,
        cache: "no-store",
      });
      if (!resposta.ok) {
        throw new Error("Não foi possível consultar o histórico.");
      }

      const registros: RegistroDecisao[] = await resposta.json();

      return registros.map(mapearRegistro);
    },
  });
}
