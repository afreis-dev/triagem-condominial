import { expect, it } from "vitest";
import { contarParaAprovacao } from "./aprovacao-lote-api";
import type { Ocorrencia } from "./ocorrencias";

function ocorrencia(extra: Partial<Ocorrencia>): Ocorrencia {
  return {
    id: 1,
    protocolo: "1",
    condominioId: "7",
    titulo: "Lâmpada queimada",
    origem: "App",
    prioridade: "baixa",
    prioridadeSugerida: "baixa",
    status: "nova",
    minutosAtras: 5,
    motivo: "Corredor escuro",
    descricao: "Lâmpada queimada",
    historico: [],
    ...extra,
  };
}

it("conta só as novas classificadas, sem trava e não urgentes", () => {
  const fila = [
    ocorrencia({ id: 1, prioridade: "alta" }),
    ocorrencia({ id: 2, prioridade: "normal" }),
    ocorrencia({ id: 3, prioridade: "baixa" }),
    ocorrencia({ id: 4, prioridade: "urgente" }),
    ocorrencia({ id: 5, prioridade: "alta", travada: true }),
    ocorrencia({ id: 6, prioridade: "normal", semClassificacao: true }),
    ocorrencia({ id: 7, prioridade: "baixa", status: "andamento" }),
    ocorrencia({ id: 8, prioridade: "alta", status: "concluida" }),
  ];

  expect(contarParaAprovacao(fila)).toBe(3);
  expect(contarParaAprovacao([])).toBe(0);
});
