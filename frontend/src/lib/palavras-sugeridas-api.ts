import { requisitarAutenticado } from "./auth";

type RespostaSugerir = {
  ok: boolean;
  id?: number;
  palavra?: string;
  status?: string;
  erros?: unknown;
};

export async function sugerirEAprovarPalavraRisco(condominioId: string, palavra: string): Promise<void> {
  const termo = palavra.trim().toLowerCase();
  if (!termo) throw new Error("Informe a palavra.");

  const resposta = await requisitarAutenticado(
    `/condominios/${encodeURIComponent(condominioId)}/palavras-risco-sugeridas`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ palavra: termo }),
    },
  );
  const dados = (await resposta.json().catch(() => null)) as RespostaSugerir | null;
  if (!resposta.ok || !dados?.ok) {
    throw new Error("Não foi possível sugerir a palavra.");
  }

  let id = dados.id;
  if (!id) {
    const listaResp = await requisitarAutenticado(
      `/condominios/${encodeURIComponent(condominioId)}/palavras-risco-sugeridas`,
      { cache: "no-store" },
    );
    const lista = (await listaResp.json().catch(() => null)) as { sugeridas?: { id: number; palavra: string }[] } | null;
    id = lista?.sugeridas?.find((s) => s.palavra.toLowerCase() === termo)?.id;
  }
  if (!id) throw new Error("Não foi possível localizar a sugestão para aprovar.");

  const aprovarResp = await requisitarAutenticado(
    `/palavras-risco-sugeridas/${encodeURIComponent(String(id))}/aprovar`,
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({}) },
  );
  if (!aprovarResp.ok) throw new Error("Não foi possível aprovar a palavra.");
}