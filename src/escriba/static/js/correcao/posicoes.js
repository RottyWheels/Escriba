// Funções puras da correção (ADR 0016: testadas com Vitest em frontend/testes/).
// Sem DOM e sem estado: só posições, retângulos, ocorrências e a soma das notas.

/** Quantos code points tem o texto (o servidor indexa o texto em NFC por code point). */
export function contarCodePoints(texto) {
  let total = 0;
  for (const _ of texto) total += 1;
  return total;
}

/**
 * Posição em code points de um ponto dentro do texto: `antes` são os textos dos nós
 * que vêm antes do ponto, `parcial` é o início do nó onde o ponto cai (em UTF-16,
 * como o navegador dá).
 */
export function deslocamento(antes, parcial = "") {
  return antes.reduce((soma, texto) => soma + contarCodePoints(texto), 0) + contarCodePoints(parcial);
}

/** Converte um índice UTF-16 do texto em índice de code points. */
export function utf16ParaCodePoints(texto, indice) {
  return contarCodePoints(texto.slice(0, indice));
}

/** Converte um índice de code points em índice UTF-16. */
export function codePointsParaUtf16(texto, indice) {
  let utf16 = 0;
  let contados = 0;
  for (const caractere of texto) {
    if (contados === indice) break;
    utf16 += caractere.length;
    contados += 1;
  }
  return utf16;
}

const LETRA = "[\\p{L}\\p{M}\\p{N}_]";

function escapar(texto) {
  return texto.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * RF23: posições [inicio, fim) em code points de todas as ocorrências do trecho como
 * palavra inteira, sem diferenciar maiúsculas. Mesma regra de correcao/marcacao.py.
 */
export function ocorrencias(texto, trecho) {
  const limpo = trecho.trim();
  if (!limpo) return [];
  const padrao = new RegExp(`(?<!${LETRA})${escapar(limpo)}(?!${LETRA})`, "giu");
  const achados = [];
  for (const achado of texto.matchAll(padrao)) {
    const inicio = utf16ParaCodePoints(texto, achado.index);
    achados.push([inicio, inicio + contarCodePoints(achado[0])]);
  }
  return achados;
}

function limitar(valor) {
  return Math.min(1, Math.max(0, valor));
}

function arredondar(valor) {
  return Math.round(valor * 10000) / 10000;
}

/**
 * Retângulo arrastado sobre a página (dois cantos em pixels, em qualquer ordem) em
 * coordenadas entre 0 e 1, com a origem no canto superior esquerdo. Fica dentro da
 * página; um retângulo sem área dá null.
 */
export function normalizarRetangulo(ax, ay, bx, by, largura, altura) {
  if (!(largura > 0 && altura > 0)) return null;
  const x0 = arredondar(limitar(Math.min(ax, bx) / largura));
  const y0 = arredondar(limitar(Math.min(ay, by) / altura));
  const x1 = arredondar(limitar(Math.max(ax, bx) / largura));
  const y1 = arredondar(limitar(Math.max(ay, by) / altura));
  const resultado = { x: x0, y: y0, largura: arredondar(x1 - x0), altura: arredondar(y1 - y0) };
  if (resultado.largura <= 0 || resultado.altura <= 0) return null;
  return resultado;
}

/** Em porcentagem com até duas casas, como o formulário recebe. */
export function emPorcentagem(retangulo) {
  const porcento = (valor) => Math.round(valor * 10000) / 100;
  return {
    x: porcento(retangulo.x),
    y: porcento(retangulo.y),
    largura: porcento(retangulo.largura),
    altura: porcento(retangulo.altura),
  };
}

/** RF27: a soma das cinco notas; enquanto faltar alguma, null. */
export function somarNotas(valores) {
  if (valores.length !== 5 || valores.some((valor) => valor === "" || valor == null)) return null;
  return valores.reduce((soma, valor) => soma + Number(valor), 0);
}

/**
 * Preenche um texto vindo do servidor (já traduzido, ADR 0025) trocando cada {nome}
 * pelo valor. Nomes sem valor ficam como estão.
 */
export function preencher(modelo, valores) {
  return modelo.replace(/\{(\w+)\}/g, (inteiro, nome) =>
    Object.hasOwn(valores, nome) ? String(valores[nome]) : inteiro,
  );
}

/**
 * Onde pôr o menu flutuante (em pixels da janela, para `position: fixed`) junto da
 * seleção: centrado no trecho, dentro da janela, acima dele quando couber e abaixo
 * quando não. `preferirAbaixo` serve ao toque, onde o menu do sistema já ocupa o
 * espaço acima da seleção.
 */
export function posicionarMenu(ancora, tamanho, janela, opcoes = {}) {
  const { margem = 8, folga = 6, preferirAbaixo = false } = opcoes;
  const maximoEsquerda = Math.max(margem, janela.largura - tamanho.largura - margem);
  const centro = ancora.left + ancora.width / 2 - tamanho.largura / 2;
  const left = Math.min(maximoEsquerda, Math.max(margem, centro));

  const espacoAcima = ancora.top - margem;
  const espacoAbaixo = janela.altura - ancora.bottom - margem;
  const cabeAcima = espacoAcima >= tamanho.altura + folga;
  const cabeAbaixo = espacoAbaixo >= tamanho.altura + folga;
  let abaixo;
  if (cabeAcima && cabeAbaixo) abaixo = preferirAbaixo;
  else if (cabeAcima || cabeAbaixo) abaixo = cabeAbaixo;
  else abaixo = espacoAbaixo >= espacoAcima;

  const bruto = abaixo ? ancora.bottom + folga : ancora.top - folga - tamanho.altura;
  const maximoTopo = Math.max(margem, janela.altura - tamanho.altura - margem);
  const top = Math.min(maximoTopo, Math.max(margem, bruto));
  return { left, top, abaixo };
}

/** Posições [inicio, fim) em code points de cada palavra do texto, para escolher pelo teclado. */
export function palavras(texto) {
  const achadas = [];
  for (const achado of texto.matchAll(new RegExp(`${LETRA}+(?:['’-]${LETRA}+)*`, "gu"))) {
    const inicio = utf16ParaCodePoints(texto, achado.index);
    achadas.push([inicio, inicio + contarCodePoints(achado[0])]);
  }
  return achadas;
}

const DIRECOES = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};

/**
 * Área (entre 0 e 1) depois de uma seta: move o retângulo ou, com `redimensionar`,
 * muda a largura e a altura. Fica dentro da página e nunca menor que o passo.
 * Devolve null se a tecla não é uma seta.
 */
export function ajustarArea(area, tecla, redimensionar = false, passo = 0.02) {
  if (!Object.hasOwn(DIRECOES, tecla)) return null;
  const [dx, dy] = DIRECOES[tecla].map((sinal) => sinal * passo);
  const entre = (valor, minimo, maximo) => arredondar(Math.min(maximo, Math.max(minimo, valor)));
  if (redimensionar) {
    return {
      ...area,
      largura: entre(area.largura + dx, passo, 1 - area.x),
      altura: entre(area.altura + dy, passo, 1 - area.y),
    };
  }
  return {
    ...area,
    x: entre(area.x + dx, 0, 1 - area.largura),
    y: entre(area.y + dy, 0, 1 - area.altura),
  };
}
