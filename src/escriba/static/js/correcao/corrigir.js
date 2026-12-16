// Tela de correção (professor). Melhora o formulário que já funciona sem JavaScript:
// - a seleção na folha preenche o trecho e as posições do novo marcador (RF21);
// - destaca todas as ocorrências da palavra selecionada e diz quantas são (RF23);
// - soma as notas enquanto o professor preenche (RF27).
// Sem eval, sem estilo inline e sem HTML montado a partir de texto (CSP e RS05).
import {
  codePointsParaUtf16,
  deslocamento,
  ocorrencias,
  preencher,
  somarNotas,
} from "./posicoes.js";
import { criarMenu } from "./menu.js";

const folha = document.querySelector("[data-folha]");
const formMarcador = document.querySelector('[data-form-marcador="texto"]');

/** Nós de texto da redação, na ordem, sem os selos e rótulos dos marcadores. */
function nosDoTexto() {
  const nos = [];
  const caminho = document.createTreeWalker(folha, NodeFilter.SHOW_TEXT, {
    acceptNode: (no) =>
      no.parentElement.closest("[data-fora-do-texto]")
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT,
  });
  while (caminho.nextNode()) nos.push(caminho.currentNode);
  return nos;
}

/** Posição em code points de um ponto (nó, offset) da seleção dentro da folha. */
function posicaoDoPonto(nos, container, offset) {
  const ponto = document.createRange();
  ponto.setStart(container, offset);
  const antes = [];
  for (const no of nos) {
    if (no === container) return deslocamento(antes, no.data.slice(0, offset));
    if (ponto.comparePoint(no, no.length) > 0) break;
    antes.push(no.data);
  }
  return deslocamento(antes);
}

/** Range do DOM que cobre [inicio, fim) em code points do texto. */
function rangeDe(nos, inicio, fim) {
  const range = document.createRange();
  let contados = 0;
  let comecou = false;
  for (const no of nos) {
    const tamanho = [...no.data].length;
    if (!comecou && inicio < contados + tamanho) {
      range.setStart(no, codePointsParaUtf16(no.data, inicio - contados));
      comecou = true;
    }
    if (comecou && fim <= contados + tamanho) {
      range.setEnd(no, codePointsParaUtf16(no.data, fim - contados));
      return range;
    }
    contados += tamanho;
  }
  return null;
}

function anunciar(texto) {
  const regiao = document.querySelector("[data-anuncio]");
  if (regiao) regiao.textContent = texto;
}

function destacarOcorrencias(nos, trecho) {
  if (!("highlights" in CSS)) return;
  CSS.highlights.delete("ocorrencias");
  const texto = nos.map((no) => no.data).join("");
  const achados = ocorrencias(texto, trecho);
  if (achados.length < 2) return;
  const ranges = achados.map(([inicio, fim]) => rangeDe(nos, inicio, fim)).filter(Boolean);
  CSS.highlights.set("ocorrencias", new Highlight(...ranges));
  const modelo = document.querySelector("[data-anuncio]")?.dataset.ocorrencias;
  if (modelo) anunciar(preencher(modelo, { trecho: trecho.trim(), n: achados.length }));
}

if (folha && formMarcador) {
  const campos = {
    inicio: formMarcador.querySelector('[name="inicio"]'),
    fim: formMarcador.querySelector('[name="fim"]'),
    trecho: formMarcador.querySelector('[name="trecho"]'),
    ocorrencia: formMarcador.querySelector('[name="ocorrencia"]'),
  };

  // Digitar o trecho à mão volta ao caminho sem JavaScript (trecho e ocorrência).
  campos.trecho.addEventListener("input", () => {
    campos.inicio.value = "";
    campos.fim.value = "";
  });

  // O menu aparece quando a seleção termina (soltar o mouse ou o dedo, ou uma tecla), e
  // não a cada mudança: assim ele não pula enquanto o professor ainda arrasta.
  let selecaoGuardada = null;
  const menu = criarMenu(formMarcador, {
    aoFechar: () => {
      // Esc devolve a seleção, para o professor continuar de onde estava.
      if (!selecaoGuardada) return;
      const selecao = document.getSelection();
      selecao.removeAllRanges();
      selecao.addRange(selecaoGuardada);
    },
    aoPedir: () => abrirMenu(),
  });

  function abrirMenu() {
    if (!menu || !lerSelecao()) return;
    selecaoGuardada = document.getSelection().getRangeAt(0).cloneRange();
    menu.mostrar(() => selecaoGuardada.getBoundingClientRect());
  }
  const abrirDepois = () => setTimeout(abrirMenu, 0);
  folha.addEventListener("pointerup", abrirDepois);
  folha.addEventListener("keyup", (evento) => {
    if (evento.key.startsWith("Arrow") || evento.key === "Shift") abrirDepois();
  });

  /** Copia a seleção da folha para os campos do formulário; false se não há seleção válida. */
  function lerSelecao() {
    const selecao = document.getSelection();
    if (!selecao.rangeCount || selecao.isCollapsed) return false;
    const range = selecao.getRangeAt(0);
    if (!folha.contains(range.commonAncestorContainer)) return false;
    const nos = nosDoTexto();
    const inicio = posicaoDoPonto(nos, range.startContainer, range.startOffset);
    const fim = posicaoDoPonto(nos, range.endContainer, range.endOffset);
    if (fim <= inicio) return false;
    const texto = nos.map((no) => no.data).join("");
    const trecho = [...texto].slice(inicio, fim).join("");
    campos.inicio.value = inicio;
    campos.fim.value = fim;
    campos.trecho.value = trecho;
    campos.ocorrencia.value = "1";
    destacarOcorrencias(nos, trecho);
    return true;
  }

  document.addEventListener("selectionchange", lerSelecao);
}

const formNotas = document.querySelector("[data-form-notas]");
if (formNotas) {
  const selects = [...formNotas.querySelectorAll("select[data-nota]")];
  const saida = formNotas.querySelector("[data-soma]");
  const atualizar = () => {
    const soma = somarNotas(selects.map((select) => select.value));
    saida.textContent = soma === null ? "—" : String(soma);
  };
  for (const select of selects) select.addEventListener("change", atualizar);
}
