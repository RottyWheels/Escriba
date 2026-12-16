// Páginas do PDF com o PDF.js (RF32), servido pelo próprio sistema (ADR 0017):
// sem scripts do PDF, sem eval e sem XFA. Posiciona as áreas marcadas e, na tela do
// professor, deixa arrastar um retângulo sobre a página para preencher o formulário.
import * as pdfjs from "../../vendor/pdfjs/pdf.min.mjs";
import { criarMenu } from "./menu.js";
import { emPorcentagem, normalizarRetangulo } from "./posicoes.js";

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

function permitirArrastar(figura, form, menu) {
  const canvas = figura.querySelector("canvas");
  const rascunho = document.createElement("div");
  rascunho.className = "area-pdf area-pdf--rascunho";
  rascunho.hidden = true;
  figura.append(rascunho);
  let inicio = null;

  const ponto = (evento) => {
    const caixa = canvas.getBoundingClientRect();
    return [evento.clientX - caixa.left, evento.clientY - caixa.top, caixa.width, caixa.height];
  };

  canvas.addEventListener("pointerdown", (evento) => {
    inicio = ponto(evento);
    canvas.setPointerCapture(evento.pointerId);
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
    if (!area) return;
    const porcentagem = emPorcentagem(area);
    form.querySelector('[name="pagina"]').value = figura.dataset.pagina;
    for (const [nome, valor] of Object.entries(porcentagem)) {
      form.querySelector(`[name="${nome}"]`).value = valor;
    }
    // Com o menu, o tipo se escolhe junto da área; sem ele, vale o formulário da lateral.
    if (menu) menu.mostrar(() => rascunho.getBoundingClientRect());
    else {
      form.closest("details")?.setAttribute("open", "");
      form.querySelector('[name="tipo"]').focus();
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
  const form = document.querySelector('[data-form-marcador="pdf"]');
  const menu = form ? criarMenu(form) : null;
  for (const figura of figuras) {
    await desenhar(documento, figura);
    if (form && conteiner.hasAttribute("data-editavel")) permitirArrastar(figura, form, menu);
  }
}

iniciar().catch(() => {
  const aviso = conteiner?.querySelector("[data-pdf-aviso]");
  if (aviso?.dataset.erro) aviso.textContent = aviso.dataset.erro;
});
