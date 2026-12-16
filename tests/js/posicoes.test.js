import { describe, expect, it } from "vitest";

import {
  ajustarArea,
  palavras,
  codePointsParaUtf16,
  contarCodePoints,
  deslocamento,
  emPorcentagem,
  normalizarRetangulo,
  ocorrencias,
  posicionarMenu,
  preencher,
  somarNotas,
  utf16ParaCodePoints,
} from "../../src/escriba/static/js/correcao/posicoes.js";

describe("posições em code points (ADR 0018: o servidor indexa o texto em NFC)", () => {
  it("conta code points, não unidades UTF-16", () => {
    expect(contarCodePoints("abc")).toBe(3);
    expect(contarCodePoints("é")).toBe(1);
    expect(contarCodePoints("😀")).toBe(1);
    expect("😀".length).toBe(2);
    // Emoji com ZWJ: três code points, como o Python conta.
    expect(contarCodePoints("👩‍🏫")).toBe(3);
  });

  it("soma os nós anteriores e o início do nó do ponto", () => {
    expect(deslocamento([])).toBe(0);
    expect(deslocamento(["Olá, ", "😀 "], "mun")).toBe(5 + 2 + 3);
  });

  it("converte índices entre UTF-16 e code points", () => {
    const texto = "a😀b👩‍🏫c";
    expect(utf16ParaCodePoints(texto, 3)).toBe(2); // depois do 😀
    expect(codePointsParaUtf16(texto, 2)).toBe(3);
    expect(codePointsParaUtf16(texto, 0)).toBe(0);
    const fim = contarCodePoints(texto);
    expect(codePointsParaUtf16(texto, fim)).toBe(texto.length);
  });
});

describe("ocorrências (RF23), mesma regra de correcao/marcacao.py", () => {
  const texto = "O carro andou. Depois o carro parou, e o Carro voltou; o carrossel girou.";

  it("acha a palavra inteira, sem diferenciar maiúsculas", () => {
    const achados = ocorrencias(texto, "carro");
    expect(achados.map(([i, f]) => texto.slice(i, f))).toEqual(["carro", "carro", "Carro"]);
  });

  it("não corta palavras com acento", () => {
    expect(ocorrencias("ação reação ação", "ação")).toEqual([
      [0, 4],
      [12, 16],
    ]);
  });

  it("devolve posições em code points depois de emoji", () => {
    expect(ocorrencias("😀 sol e sol", "sol")).toEqual([
      [2, 5],
      [8, 11],
    ]);
  });

  it("trata o trecho como texto, não como expressão regular", () => {
    expect(ocorrencias("custa (5) reais e 5 reais", "(5)")).toEqual([[6, 9]]);
    expect(ocorrencias("a.b e axb", "a.b")).toEqual([[0, 3]]);
  });

  it("ignora trecho vazio", () => {
    expect(ocorrencias("abc", "   ")).toEqual([]);
  });
});

describe("retângulo da área no PDF (RF32)", () => {
  it("normaliza para 0..1 com a origem no canto superior esquerdo", () => {
    expect(normalizarRetangulo(10, 20, 60, 70, 100, 200)).toEqual({
      x: 0.1,
      y: 0.1,
      largura: 0.5,
      altura: 0.25,
    });
  });

  it("aceita o arrasto em qualquer direção", () => {
    expect(normalizarRetangulo(60, 70, 10, 20, 100, 200)).toEqual(
      normalizarRetangulo(10, 20, 60, 70, 100, 200),
    );
  });

  it("corta o que passa da página", () => {
    expect(normalizarRetangulo(-10, -10, 150, 50, 100, 100)).toEqual({
      x: 0,
      y: 0,
      largura: 1,
      altura: 0.5,
    });
  });

  it("um clique sem arrasto ou uma página sem tamanho não marcam nada", () => {
    expect(normalizarRetangulo(10, 10, 10, 50, 100, 100)).toBeNull();
    expect(normalizarRetangulo(0, 0, 10, 10, 0, 100)).toBeNull();
  });

  it("vira porcentagem com duas casas para o formulário", () => {
    expect(emPorcentagem({ x: 0.12345, y: 0.5, largura: 0.3, altura: 0.07 })).toEqual({
      x: 12.35,
      y: 50,
      largura: 30,
      altura: 7,
    });
  });
});

describe("soma das notas (RF27)", () => {
  it("soma as cinco competências", () => {
    expect(somarNotas(["200", "160", "120", "80", "40"])).toBe(600);
  });

  it("fica vazia enquanto falta alguma", () => {
    expect(somarNotas(["200", "", "120", "80", "40"])).toBeNull();
    expect(somarNotas(["200"])).toBeNull();
  });
});

describe("preencher", () => {
  it("troca os nomes pelos valores no texto vindo do servidor", () => {
    expect(preencher("“{trecho}” aparece {n} vezes na redação.", { trecho: "casa", n: 3 })).toBe(
      "“casa” aparece 3 vezes na redação.",
    );
  });

  it("deixa como está o nome sem valor", () => {
    expect(preencher("{a} e {b}", { a: 1 })).toBe("1 e {b}");
  });
});

describe("posição do menu flutuante junto da seleção", () => {
  const janela = { largura: 1000, altura: 800 };
  const menu = { largura: 300, altura: 100 };
  const trecho = (esquerda, topo, largura = 100, altura = 24) => ({
    left: esquerda,
    top: topo,
    width: largura,
    bottom: topo + altura,
  });

  it("fica acima do trecho e centrado nele quando cabe", () => {
    const { left, top, abaixo } = posicionarMenu(trecho(400, 300), menu, janela);
    expect(abaixo).toBe(false);
    expect(left).toBe(400 + 50 - 150);
    expect(top).toBe(300 - 6 - 100);
  });

  it("vai para baixo quando não cabe acima", () => {
    const { top, abaixo } = posicionarMenu(trecho(400, 50), menu, janela);
    expect(abaixo).toBe(true);
    expect(top).toBe(50 + 24 + 6);
  });

  it("prefere abaixo no toque quando cabe dos dois lados", () => {
    const { abaixo } = posicionarMenu(trecho(400, 300), menu, janela, { preferirAbaixo: true });
    expect(abaixo).toBe(true);
  });

  it("não sai da janela pelos lados", () => {
    expect(posicionarMenu(trecho(0, 300, 20), menu, janela).left).toBe(8);
    expect(posicionarMenu(trecho(980, 300, 20), menu, janela).left).toBe(1000 - 300 - 8);
  });

  it("numa janela estreita, encosta na margem esquerda", () => {
    expect(posicionarMenu(trecho(50, 300), menu, { largura: 280, altura: 800 }).left).toBe(8);
  });

  it("sem espaço em nenhum lado, escolhe o maior e fica dentro da janela", () => {
    const baixa = { largura: 1000, altura: 150 };
    const { top, abaixo } = posicionarMenu(trecho(400, 100), menu, baixa);
    expect(abaixo).toBe(false);
    expect(top).toBeGreaterThanOrEqual(8);
    expect(top).toBeLessThanOrEqual(150 - 100 - 8);
  });
});

describe("palavras", () => {
  it("dá as posições de cada palavra em code points, sem a pontuação", () => {
    expect(palavras("😀 Sem leitura, não.")).toEqual([[2, 5], [6, 13], [15, 18]]);
  });

  it("mantém junta a palavra com hífen", () => {
    expect(palavras("guarda-chuva novo")).toEqual([[0, 12], [13, 17]]);
  });
});

describe("ajustarArea", () => {
  const area = { x: 0.1, y: 0.1, largura: 0.3, altura: 0.06 };

  it("move com as setas", () => {
    expect(ajustarArea(area, "ArrowRight")).toEqual({ ...area, x: 0.12 });
    expect(ajustarArea(area, "ArrowUp")).toEqual({ ...area, y: 0.08 });
  });

  it("muda o tamanho quando pedido", () => {
    expect(ajustarArea(area, "ArrowDown", true)).toEqual({ ...area, altura: 0.08 });
    expect(ajustarArea(area, "ArrowLeft", true)).toEqual({ ...area, largura: 0.28 });
  });

  it("não sai da página nem some", () => {
    expect(ajustarArea({ ...area, x: 0 }, "ArrowLeft").x).toBe(0);
    expect(ajustarArea({ ...area, x: 0.7 }, "ArrowRight").x).toBe(0.7);
    expect(ajustarArea({ ...area, altura: 0.02 }, "ArrowUp", true).altura).toBe(0.02);
  });

  it("ignora as outras teclas", () => {
    expect(ajustarArea(area, "Enter")).toBeNull();
  });
});
