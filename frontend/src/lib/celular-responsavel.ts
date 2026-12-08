import { mascaraCelular, somenteDigitos } from "./chamado";

/** Põe no campo do delegar o celular cadastrado, ou deixa vazio se ele não tiver 10 ou 11 dígitos. */
export function celularParaCampo(celular?: string | null): string {
  const digitos = (celular ?? "").replace(/[\s()-]/g, "");
  return /^\d{10,11}$/.test(digitos) ? mascaraCelular(digitos) : "";
}

/** Confere o celular do delegar com a mesma regra do back-end. */
export function erroCelular(celular: string): string | undefined {
  const digitos = somenteDigitos(celular);
  if (!digitos) return "Informe o celular";
  if (digitos.length < 10 || digitos.length > 11) return "Celular deve ter 10 ou 11 dígitos";
  return undefined;
}
