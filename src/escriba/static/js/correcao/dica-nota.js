// Dica com a descrição do nível de uma nota (ADR 0065): aparece ao passar o mouse, clicar,
// tocar ou focar pelo teclado. O leitor de tela recebe o texto pelo aria-describedby do
// botão. Segue o WCAG 1.4.13: Esc dispensa, o ponteiro pode ir até a dica, e ela fica até
// sair ou ser dispensada.
import { posicionarMenu } from "./posicoes.js";

const itens = document.querySelectorAll(".notas__item");

if (itens.length) {
  let item = null;
  let espera = null;

  const dicaDe = (alvo) => alvo.querySelector("[data-dica-nota]");

  function posicionar() {
    const dica = dicaDe(item);
    const { left, top } = posicionarMenu(
      item.getBoundingClientRect(),
      { largura: dica.offsetWidth, altura: dica.offsetHeight },
      { largura: window.innerWidth, altura: window.innerHeight },
    );
    dica.style.left = `${left}px`;
    dica.style.top = `${top}px`;
  }

  function esconder() {
    clearTimeout(espera);
    if (item) dicaDe(item).hidden = true;
    item = null;
  }

  // Um intervalo antes de sumir, para o ponteiro atravessar do botão até a dica.
  function esconderDepois() {
    clearTimeout(espera);
    espera = setTimeout(esconder, 300);
  }

  function mostrar(novo) {
    clearTimeout(espera);
    if (item !== novo) esconder();
    item = novo;
    dicaDe(item).hidden = false;
    posicionar();
  }

  for (const cada of itens) {
    cada.addEventListener("pointerenter", (evento) => {
      if (evento.pointerType !== "touch") mostrar(cada);
    });
    cada.addEventListener("pointerleave", (evento) => {
      if (evento.pointerType !== "touch" && item === cada) esconderDepois();
    });
    cada.addEventListener("click", () => mostrar(cada));
    cada.addEventListener("focusin", (evento) => {
      if (evento.target.matches(":focus-visible")) mostrar(cada);
    });
    cada.addEventListener("focusout", () => {
      if (item === cada) esconder();
    });
    // Clicar no texto da dica não tira o foco do botão (o que a fecharia).
    dicaDe(cada).addEventListener("mousedown", (evento) => evento.preventDefault());
  }

  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") esconder();
  });
  document.addEventListener("pointerdown", (evento) => {
    if (item && !item.contains(evento.target)) esconder();
  });
  window.addEventListener("resize", () => item && posicionar());
  window.addEventListener("scroll", () => item && posicionar(), { passive: true });
}
