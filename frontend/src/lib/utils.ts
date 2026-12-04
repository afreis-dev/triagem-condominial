import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Rola a página só o necessário para a seção aparecer. */
export function mostrarSecao(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
