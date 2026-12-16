// Páginas do PDF com o PDF.js (RF32), servido pelo próprio sistema (ADR 0017):
// sem scripts do PDF, sem eval e sem XFA. Posiciona as áreas marcadas e, na tela do
// professor, deixa escolher uma área (arrastando ou pelo teclado) e marcá-la pelo menu.
import * as pdfjs from "../../vendor/pdfjs/pdf.min.mjs";
import { criarMenu } from "./menu.js";
import { ajustarArea, emPorcentagem, normalizarRetangulo, preencher } from "./posicoes.js";

const base = new URL("../../vendor/pdfjs/", import.meta.url);
pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdf.worker.min.mjs", base).href;

const conteiner = document.querySelector("[data-pdf]");

function posicionar(elemento, area) {
  elemento.style.left = `${area.x * 100}%`;
  elemento.style.top = `${area.y * 100}%`;
  elemento.style.width = `${area.largura * 100}%`;
  elemento.style.height = `${area.altura * 100}%`;
}

function areaDosDados(elemento) {
  const valor = (nome) => Number.parseFloat(elemento.dataset[nome]);
  return { x: valor("x"), y: valor("y"), largura: valor("largura"), altura: valor("altura") };
}

async function desenhar(documento, figura) {
  const pagina = await documento.getPage(Number(figura.dataset.pagina));
  const canvas = figura.querySelector("canvas");
  const escala = (figura.clientWidth || 800) / pagina.getViewport({ scale: 1 }).width;
  const viewport = pagina.getViewport({ scale: escala * (window.devicePixelRatio || 1) });
  canvas.width = Math.floor(viewport.width);
  canvas.height = Math.floor(viewport.height);
  await pagina.render({ canvas, viewport }).promise;
}

function permitirMarcar(figura, menu, aoUsar) {
  const canvas = figura.querySelector("canvas");
  const anuncio = document.querySelector("[data-anuncio-area]");
  const rascunho = document.createElement("div");
  rascunho.className = "area-pdf area-pdf--rascunho";
  rascunho.hidden = true;
  figura.append(rascunho);
  let inicio = null;
  let guia = null;

  function abrir(area) {
    aoUsar(figura);
    const valores = { pagina: figura.dataset.pagina, ...emPorcentagem(area) };
    for (const [nome, valor] of Object.entries(valores)) {
      menu.form.querySelector(`[name="${nome}"]`).value = valor;
    }
    menu.mostrar(() => rascunho.getBoundingClientRect());
  }

  const ponto = (evento) => {
    const caixa = canvas.getBoundingClientRect();
    return [evento.clientX - caixa.left, evento.clientY - caixa.top, caixa.width, caixa.height];
  };

  canvas.addEventListener("pointerdown", (evento) => {
    // O dedo só marca com o modo ligado; fora dele, o gesto é do navegador (rolar e zoom).
    if (evento.pointerType === "touch" && !conteiner.hasAttribute("data-marcando")) return;
    inicio = ponto(evento);
    canvas.setPointerCapture(evento.pointerId);
  });
  canvas.addEventListener("pointercancel", () => {
    inicio = null;
    rascunho.hidden = true;
  });
  canvas.addEventListener("pointermove", (evento) => {
    if (!inicio) return;
    const [x, y, largura, altura] = ponto(evento);
    const area = normalizarRetangulo(inicio[0], inicio[1], x, y, largura, altura);
    rascunho.hidden = !area;
    if (area) posicionar(rascunho, area);
  });
  canvas.addEventListener("pointerup", (evento) => {
    if (!inicio) return;
    const [x, y, largura, altura] = ponto(evento);
    const area = normalizarRetangulo(inicio[0], inicio[1], x, y, largura, altura);
    inicio = null;
    if (area) abrir(area);
  });

  // Pelo teclado: a página recebe o foco, as setas movem a área, Shift com as setas muda o
  // tamanho, Enter abre o menu e Esc desiste.
  figura.tabIndex = 0;
  figura.setAttribute("role", "group");
  if (anuncio) {
    figura.setAttribute(
      "aria-label",
      preencher(anuncio.dataset.paginaRotulo, { n: figura.dataset.pagina }),
    );
  }
  figura.setAttribute("aria-describedby", "dica-teclado");
  figura.addEventListener("keydown", (evento) => {
    if (evento.target !== figura || evento.altKey || evento.ctrlKey || evento.metaKey) return;
    if (evento.key === "Escape") {
      guia = null;
      rascunho.hidden = true;
    } else if (evento.key === "Enter" && guia) {
      evento.preventDefault();
      abrir(guia);
      menu.focar();
    } else {
      const inicial = { x: 0.1, y: 0.1, largura: 0.3, altura: 0.06 };
      const proxima = ajustarArea(guia ?? inicial, evento.key, evento.shiftKey);
      if (!proxima) return;
      evento.preventDefault();
      menu.esconder();
      // A primeira seta só mostra a área; as seguintes a movem.
      guia = guia ? proxima : inicial;
      posicionar(rascunho, guia);
      rascunho.hidden = false;
      rascunho.scrollIntoView({ block: "nearest" });
      if (anuncio) anuncio.textContent = preencher(anuncio.dataset.modelo, emPorcentagem(guia));
    }
  });
}

async function iniciar() {
  if (!conteiner) return;
  const figuras = [...conteiner.querySelectorAll("[data-pagina]")];
  for (const figura of figuras) {
    for (const area of figura.querySelectorAll(".area-pdf")) posicionar(area, areaDosDados(area));
  }
  const documento = await pdfjs.getDocument({
    url: conteiner.dataset.pdf,
    isEvalSupported: false,
    enableXfa: false,
    standardFontDataUrl: new URL("standard_fonts/", base).href,
    wasmUrl: new URL("wasm/", base).href,
  }).promise;
  conteiner.querySelector("[data-pdf-aviso]")?.remove();
  const modo = document.querySelector("[data-marcar-area]");
  modo?.addEventListener("click", () => {
    const ligado = conteiner.toggleAttribute("data-marcando");
    modo.setAttribute("aria-pressed", String(ligado));
  });
  let emUso = null;
  const menu = criarMenu({
    // Esc no menu devolve o foco à página, se ele estava no menu.
    aoFechar: () => {
      if (!document.activeElement || document.activeElement === document.body) {
        emUso?.focus({ preventScroll: true });
      }
    },
  });
  for (const figura of figuras) {
    await desenhar(documento, figura);
    if (menu && conteiner.hasAttribute("data-editavel")) {
      permitirMarcar(figura, menu, (usada) => {
        emUso = usada;
      });
    }
  }
}

iniciar().catch(() => {
  const aviso = conteiner?.querySelector("[data-pdf-aviso]");
  if (aviso?.dataset.erro) aviso.textContent = aviso.dataset.erro;
});
