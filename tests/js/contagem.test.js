import { describe, expect, it } from "vitest";

import { contarPalavras, estimarLinhas } from "../../src/escriba/static/js/redacoes/contagem.js";

describe("contarPalavras", () => {
  it("conta trechos com letra ou número", () => {
    expect(contarPalavras("")).toBe(0);
    expect(contarPalavras("  \n ")).toBe(0);
    expect(contarPalavras("A redação — em 2026 — é sua.")).toBe(6);
    expect(contarPalavras("guarda-chuva d'água")).toBe(2);
  });
});

describe("estimarLinhas", () => {
  it("não conta texto vazio nem linha em branco", () => {
    expect(estimarLinhas("")).toBe(0);
    expect(estimarLinhas("um\n\n\ndois\r\ntrês")).toBe(3);
  });

  it("quebra entre palavras", () => {
    expect(estimarLinhas("aaaa bbbb", 9)).toBe(1);
    expect(estimarLinhas("aaaa bbbbb", 9)).toBe(2);
  });

  it("divide a palavra maior que a linha", () => {
    expect(estimarLinhas("a".repeat(25), 10)).toBe(3);
    expect(estimarLinhas("a".repeat(20), 10)).toBe(2);
  });

  it("conta acento composto como um caractere", () => {
    expect(estimarLinhas("a\u0301".repeat(10), 10)).toBe(1);
  });
});
