// Menu flutuante de marcadores junto da seleção (texto) ou da área arrastada (PDF).
// Melhora o formulário "Novo marcador", que continua funcionando sem JavaScript.
// - Um botão por tipo: escolher o tipo envia o formulário com o trecho ou a área guardados.
// - Teclado: Alt+M entra no menu; Esc fecha; setas esquerda e direita trocam de botão.
// - Sem eval, sem HTML montado a partir de texto e posição por CSSOM (CSP e RS05).
import { posicionarMenu } from "./posicoes.js";

const CAMPOS_DA_MARCACAO = [
  "inicio", "fim", "trecho", "ocorrencia", "pagina", "x", "y", "largura", "altura",
];

/**
 * Liga o menu ao formulário de marcador. Devolve null se a página não tem o menu.
 * `aoFechar` roda quando o professor fecha o menu com Esc; `aoPedir`, quando ele
 * aperta Alt+M com o menu fechado (o chamador abre o menu se houver seleção).
 */
export function criarMenu(form, { aoFechar, aoPedir } = {}) {
  const menu = document.querySelector("[data-menu-selecao]");
  if (!menu || !form) return null;
  const botoes = [...menu.querySelectorAll("[data-tipo]")];
  const comentario = menu.querySelector("[data-menu-comentario]");
  const aviso = document.querySelector("[data-anuncio-menu]");
  const toque = window.matchMedia("(pointer: coarse)");
  let ancora = null;
  let guardados = null;

  const aberto = () => !menu.hidden;

  function posicionar() {
    if (!ancora) return;
    const caixa = ancora();
    if (!caixa) return;
    const { left, top } = posicionarMenu(
      caixa,
      { largura: menu.offsetWidth, altura: menu.offsetHeight },
      { largura: window.innerWidth, altura: window.innerHeight },
      { preferirAbaixo: toque.matches },
    );
    menu.style.left = `${left}px`;
    menu.style.top = `${top}px`;
  }

  function esconder() {
    menu.hidden = true;
    ancora = null;
    guardados = null;
  }

  /** `qualAncora()` devolve o retângulo (da janela) do que foi marcado, a cada chamada. */
  function mostrar(qualAncora) {
    guardados = Object.fromEntries(
      CAMPOS_DA_MARCACAO.map((nome) => [nome, form.querySelector(`[name="${nome}"]`)?.value ?? ""]),
    );
    ancora = qualAncora;
    comentario.value = "";
    menu.hidden = false;
    posicionar();
    if (aviso) aviso.textContent = menu.dataset.dica;
  }

  function aplicar(botao) {
    if (!guardados) return;
    for (const [nome, valor] of Object.entries(guardados)) {
      const campo = form.querySelector(`[name="${nome}"]`);
      if (campo) campo.value = valor;
    }
    form.querySelector('[name="tipo"]').value = botao.dataset.tipo;
    form.querySelector('[name="comentario"]').value = comentario.value;
    esconder();
    form.requestSubmit();
  }

  function fechar() {
    esconder();
    aoFechar?.();
  }

  for (const botao of botoes) botao.addEventListener("click", () => aplicar(botao));
  // Apertar um botão não pode desfazer a seleção do texto (Firefox e Safari fazem isso).
  menu.addEventListener("mousedown", (evento) => {
    if (evento.target.closest("button")) evento.preventDefault();
  });
  // Enter no comentário não envia nada: o tipo é que dispara o envio.
  comentario.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter") evento.preventDefault();
  });
  menu.addEventListener("keydown", (evento) => {
    const atual = botoes.indexOf(document.activeElement);
    if (atual < 0 || !["ArrowLeft", "ArrowRight"].includes(evento.key)) return;
    const passo = evento.key === "ArrowRight" ? 1 : -1;
    botoes[(atual + passo + botoes.length) % botoes.length].focus();
    evento.preventDefault();
  });

  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape" && aberto()) {
      fechar();
      return;
    }
    const alt = evento.altKey && !evento.ctrlKey && !evento.metaKey && !evento.shiftKey;
    if (alt && evento.code === "KeyM") {
      evento.preventDefault();
      if (!aberto()) aoPedir?.();
      if (aberto()) botoes[0].focus();
    }
  });
  // Um clique fora do menu, em outro ponto da página, fecha o menu.
  document.addEventListener("pointerdown", (evento) => {
    if (aberto() && !menu.contains(evento.target)) esconder();
  });
  window.addEventListener("resize", () => aberto() && posicionar());
  window.addEventListener("scroll", () => aberto() && posicionar(), { passive: true });

  return { mostrar, esconder, aberto };
}
