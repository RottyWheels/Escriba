// Dica com o comentário do marcador, ao passar o mouse, focar ou tocar no trecho marcado.
// Serve à correção e ao resultado do aluno. É só visual (aria-hidden): o comentário também
// está na lista "Marcadores". Segue o WCAG 1.4.13: Esc dispensa, o ponteiro pode ir até a
// dica, e ela fica até sair ou ser dispensada.
import { posicionarMenu } from "./posicoes.js";

const folha = document.querySelector("[data-folha]");
const dica = document.querySelector("[data-dica-marcador]");

if (folha && dica) {
  const itens = [...dica.querySelectorAll("[data-dica-de]")];
  let ancora = null;
  let espera = null;

  // O menu de marcadores tem prioridade: com ele aberto, a dica não aparece.
  const menuAberto = () => document.querySelector("[data-menu-selecao]:not([hidden])") !== null;

  function posicionar() {
    const { left, top } = posicionarMenu(
      ancora.getBoundingClientRect(),
      { largura: dica.offsetWidth, altura: dica.offsetHeight },
      { largura: window.innerWidth, altura: window.innerHeight },
    );
    dica.style.left = `${left}px`;
    dica.style.top = `${top}px`;
  }

  function esconder() {
    clearTimeout(espera);
    dica.hidden = true;
    ancora = null;
  }

  // Um intervalo antes de sumir, para o ponteiro atravessar do trecho até a dica.
  function esconderDepois() {
    clearTimeout(espera);
    espera = setTimeout(esconder, 300);
  }

  function mostrar(marca, numeros) {
    if (menuAberto() || document.querySelector(".detalhe-marcador:popover-open")) return;
    clearTimeout(espera);
    let algum = false;
    for (const item of itens) {
      item.hidden = !numeros.includes(item.dataset.dicaDe);
      algum ||= !item.hidden;
    }
    if (!algum) return esconder();
    ancora = marca;
    dica.hidden = false;
    posicionar();
  }

  const comentada = (evento) => evento.target.closest?.(".marca[data-comentarios]");
  const numerosDe = (marca) => marca.dataset.comentarios.split(" ");

  folha.addEventListener("pointerover", (evento) => {
    const marca = comentada(evento);
    // Com o botão apertado o professor está selecionando texto; a dica não atrapalha.
    if (!marca || evento.pointerType === "touch" || evento.buttons) return;
    if (marca === ancora) clearTimeout(espera);
    else mostrar(marca, numerosDe(marca));
  });
  folha.addEventListener("pointerout", (evento) => {
    if (evento.pointerType === "touch" || !ancora) return;
    if (ancora.contains(evento.relatedTarget)) return;
    esconderDepois();
  });
  dica.addEventListener("pointerenter", () => clearTimeout(espera));
  dica.addEventListener("pointerleave", (evento) => {
    if (evento.pointerType !== "touch") esconderDepois();
  });

  // Toque no trecho marcado.
  folha.addEventListener("click", (evento) => {
    const marca = comentada(evento);
    if (marca && evento.pointerType === "touch") mostrar(marca, numerosDe(marca));
  });

  // Teclado: o foco no selo do marcador mostra o comentário dele.
  folha.addEventListener("focusin", (evento) => {
    const alvo = evento.target.closest("[data-marcador]");
    if (alvo) mostrar(alvo.closest(".marca"), [alvo.dataset.marcador]);
  });
  // O painel do marcador tem o mesmo comentário: aberto, a dica sai.
  document.addEventListener("toggle", (evento) => {
    if (evento.target.matches?.(".detalhe-marcador") && evento.newState === "open") esconder();
  }, true);
  folha.addEventListener("focusout", esconder);

  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape" && !dica.hidden) esconder();
  });
  document.addEventListener("pointerdown", (evento) => {
    if (!dica.hidden && !dica.contains(evento.target)) esconder();
  });
  // Se o menu de marcadores abre (seleção dentro do trecho), a dica sai da frente.
  const menu = document.querySelector("[data-menu-selecao]");
  if (menu) {
    new MutationObserver(() => menuAberto() && esconder()).observe(menu, {
      attributeFilter: ["hidden"],
    });
  }
  window.addEventListener("resize", () => ancora && posicionar());
  window.addEventListener("scroll", () => ancora && posicionar(), { passive: true });
}
