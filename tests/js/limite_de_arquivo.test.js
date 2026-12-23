import { describe, expect, it } from "vitest";
import { emMegabytes, mensagemDeExcesso } from "../../src/escriba/static/js/limite_de_arquivo.js";

const MB = 1024 * 1024;

describe("limite de arquivo", () => {
  it("arredonda para cima, para o excesso nunca parecer dentro do limite", () => {
    expect(emMegabytes(10 * MB)).toBe("10");
    expect(emMegabytes(10 * MB + 1)).toBe("10,1");
  });

  it("monta a mensagem com o tamanho e o limite", () => {
    expect(mensagemDeExcesso("{tamanho} de {limite}", 14.15 * MB, 10 * MB)).toBe("14,2 de 10");
  });
});
