// Tela de correção (professor):
// - a seleção na folha, com o mouse ou pelo teclado, abre o menu de marcadores (RF21);
// - destaca todas as ocorrências da palavra selecionada e diz quantas são (RF23);
// - soma as notas enquanto o professor preenche (RF27).
// Sem eval, sem estilo inline e sem HTML montado a partir de texto (CSP e RS05).
import {
  codePointsParaUtf16,
  deslocamento,
  ocorrencias,
  palavras,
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

  // O menu aparece quando a seleção termina (soltar o mouse ou o dedo, ou uma tecla), e
  // não a cada mudança: assim ele não pula enquanto o professor ainda arrasta.
  let selecaoGuardada = null;
  let peloTeclado = false;
  const menu = criarMenu({
    aoFechar: () => {
      // Esc devolve a seleção (e o foco, se veio do teclado), para continuar de onde estava.
      if (peloTeclado) folha.focus({ preventScroll: true });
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
  folha.addEventListener("pointerup", () => {
    peloTeclado = false;
    abrirDepois();
  });

  // Pelo teclado, com o foco na redação: as setas escolhem uma palavra, Shift estende o
  // trecho e Enter abre o menu já com o foco nos tipos. Não depende da navegação por
  // cursor do navegador.
  let escolha = null;
  function escolher(evento) {
    const nos = nosDoTexto();
    const lista = palavras(nos.map((no) => no.data).join(""));
    if (!lista.length) return;
    const passo = evento.key === "ArrowRight" ? 1 : -1;
    const limitar = (indice) => Math.min(lista.length - 1, Math.max(0, indice));
    if (!escolha || document.getSelection().isCollapsed) escolha = { de: 0, ate: 0 };
    else if (evento.shiftKey) escolha.ate = limitar(escolha.ate + passo);
    else escolha.de = escolha.ate = limitar(escolha.ate + passo);
    const primeira = lista[Math.min(escolha.de, escolha.ate)];
    const ultima = lista[Math.max(escolha.de, escolha.ate)];
    const range = rangeDe(nos, primeira[0], ultima[1]);
    if (!range) return;
    const selecao = document.getSelection();
    selecao.removeAllRanges();
    selecao.addRange(range);
    range.startContainer.parentElement.scrollIntoView({ block: "nearest" });
    anunciar([...nos.map((no) => no.data).join("")].slice(primeira[0], ultima[1]).join(""));
  }
  folha.addEventListener("keydown", (evento) => {
    if (evento.target !== folha || evento.altKey || evento.ctrlKey || evento.metaKey) return;
    if (evento.key === "ArrowLeft" || evento.key === "ArrowRight") {
      evento.preventDefault();
      menu?.esconder();
      escolher(evento);
    } else if (evento.key === "Enter") {
      evento.preventDefault();
      peloTeclado = true;
      abrirMenu();
      if (menu?.aberto()) menu.focar();
    }
  });
  // Seleção feita de outro jeito pelo teclado (navegação por cursor, leitor de tela).
  document.addEventListener("keyup", (evento) => {
    if (evento.target === folha) return;
    if (evento.target.closest?.("[data-menu-selecao], input, textarea, select")) return;
    if (evento.shiftKey || evento.key === "Shift") abrirDepois();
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
  const grupos = [...formNotas.querySelectorAll("fieldset.notas")];
  const saida = document.querySelector("[data-soma]");
  const faltam = document.querySelector("[data-faltam]");
  const atualizar = () => {
    const valores = grupos.map((grupo) => grupo.querySelector("input:checked")?.value ?? "");
    const soma = somarNotas(valores);
    saida.textContent = soma === null ? "—" : String(soma);
    const n = valores.filter((valor) => valor === "").length;
    if (n === 0) faltam.textContent = "";
    else if (n === 1) faltam.textContent = faltam.dataset.uma;
    else faltam.textContent = preencher(faltam.dataset.varias, { n });
  };
  // Motivo de nota zero (ADR 0054): marca 0 nas cinco; desfazer devolve o que havia, e dar
  // pontos a uma competência retira o motivo. O servidor aplica a mesma regra.
  const motivo = formNotas.querySelector('[name="motivo_zero"]');
  const marcar = (grupo, valor) => {
    // Valor vazio é "ainda não avaliei": nenhum botão marcado.
    for (const radio of grupo.querySelectorAll("input")) radio.checked = radio.value === valor;
  };
  const marcadas = () => grupos.map((grupo) => grupo.querySelector("input:checked")?.value ?? "");
  let antes = motivo?.value ? null : marcadas();
  formNotas.addEventListener("change", (evento) => {
    if (evento.target === motivo) {
      if (motivo.value) grupos.forEach((grupo) => marcar(grupo, "0"));
      else if (antes) grupos.forEach((grupo, i) => marcar(grupo, antes[i]));
    } else if (evento.target.type === "radio") {
      if (motivo?.value && evento.target.value !== "0") motivo.value = "";
      if (!motivo?.value) antes = marcadas();
    }
    atualizar();
  });
  atualizar();
}
