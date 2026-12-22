// Contagem de palavras e estimativa de linhas na folha do ENEM (ADR 0050). Funções puras.

export const LIMITE_DE_LINHAS = 30;
// Não há linha num texto digitado: estimamos quantos caracteres cabem numa linha manuscrita.
export const CARACTERES_POR_LINHA = 70;

/** Palavra é um trecho sem espaços com ao menos uma letra ou um número. */
export function contarPalavras(texto) {
  return texto.split(/\s+/u).filter((trecho) => /[\p{L}\p{N}]/u.test(trecho)).length;
}

/**
 * Cada parágrafo começa numa linha nova e quebra entre palavras. Linha em branco não
 * conta; palavra maior que a linha ocupa quantas precisar.
 */
export function estimarLinhas(texto, porLinha = CARACTERES_POR_LINHA) {
  let linhas = 0;
  for (const paragrafo of texto.normalize("NFC").split(/\r\n|\r|\n/)) {
    let ocupado = 0;
    for (const palavra of paragrafo.split(/\s+/u).filter(Boolean)) {
      let tamanho = [...palavra].length;
      if (ocupado > 0 && ocupado + 1 + tamanho <= porLinha) {
        ocupado += 1 + tamanho;
        continue;
      }
      linhas += 1;
      while (tamanho > porLinha) {
        linhas += 1;
        tamanho -= porLinha;
      }
      ocupado = tamanho;
    }
  }
  return linhas;
}
