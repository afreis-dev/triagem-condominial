import { expect, it } from "vitest";
import { celularParaCampo, erroCelular } from "./celular-responsavel";

it.each([
  ["(19) 90000-0001", "(19) 90000-0001"],
  ["19988887777", "(19) 98888-7777"],
  [" 19 3333-4444 ", "(19) 3333-4444"],
  ["+55 19 98888-7777", ""],
  ["1234", ""],
  [null, ""],
  [undefined, ""],
])("o campo do delegar recebe %s como %j", (cadastrado, esperado) => {
  expect(celularParaCampo(cadastrado)).toBe(esperado);
});

it.each([
  ["", "Informe o celular"],
  ["(19) 9999", "Celular deve ter 10 ou 11 dígitos"],
  ["199888877771", "Celular deve ter 10 ou 11 dígitos"],
  ["(19) 98888-7777", undefined],
  ["(19) 3333-4444", undefined],
])("o celular %j no delegar dá o erro %j", (celular, esperado) => {
  expect(erroCelular(celular)).toBe(esperado);
});
