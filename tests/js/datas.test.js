import { describe, expect, it } from "vitest";

import {
  diasEntre,
  hoje,
  partesDoDia,
  preencher,
  somarDias,
} from "../../src/escriba/static/js/atividades/datas.js";

describe("datas da tela de atividade", () => {
  it("soma dias atravessando mês e ano", () => {
    expect(somarDias("2026-12-28", 7)).toBe("2027-01-04");
    expect(somarDias("2028-02-28", 1)).toBe("2028-02-29");
  });

  it("conta os dias entre duas datas", () => {
    expect(diasEntre("2026-12-25", "2027-01-08")).toBe(14);
  });

  it("usa o dia do relógio local", () => {
    expect(hoje(new Date(2026, 0, 5, 23, 30))).toBe("2026-01-05");
  });

  it("monta as partes da folhinha", () => {
    expect(partesDoDia("2026-12-25")).toMatchObject({
      mes: "dezembro",
      dia: "25",
      semana: "sexta-feira",
      curto: "25/12",
    });
  });

  it("preenche o modelo de frase", () => {
    expect(preencher("Falta: {lista}.", { lista: "o tema" })).toBe("Falta: o tema.");
  });
});
