import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { BarraPolegar, NoPolegar } from "./BarraPolegar";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function abrir(ativo = true) {
  render(
    <BarraPolegar>
      <main>
        <NoPolegar ativo={ativo}>
          <button>Confirmar</button>
        </NoPolegar>
      </main>
    </BarraPolegar>,
  );
}

it("no computador deixa o botão no lugar e não cria a barra", () => {
  abrir();
  expect(within(screen.getByRole("main")).getByRole("button", { name: "Confirmar" })).toBeVisible();
  expect(screen.queryByRole("group", { name: "Ações" })).not.toBeInTheDocument();
});

it("no celular leva o botão para a barra do rodapé", () => {
  vi.stubGlobal("innerWidth", 390);
  abrir();
  const barra = screen.getByRole("group", { name: "Ações" });
  expect(within(barra).getByRole("button", { name: "Confirmar" })).toBeVisible();
  expect(within(screen.getByRole("main")).queryByRole("button")).not.toBeInTheDocument();
});

it("no celular o botão inativo fica no lugar", () => {
  vi.stubGlobal("innerWidth", 390);
  abrir(false);
  expect(within(screen.getByRole("main")).getByRole("button", { name: "Confirmar" })).toBeVisible();
  expect(screen.getByRole("group", { name: "Ações" })).toBeEmptyDOMElement();
});
