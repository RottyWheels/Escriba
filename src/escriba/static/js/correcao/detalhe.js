// Painel do marcador (ADR 0043). Abrir e fechar é do navegador (popover); aqui só a posição,
// junto do selo ou da área que o abriu. Sem este script, o painel abre no meio da tela.
import { posicionarMenu } from "./posicoes.js";

document.addEventListener(
  "toggle",
  (evento) => {
    const painel = evento.target;
    if (!painel.matches?.(".detalhe-marcador") || evento.newState !== "open") return;
    const botao = document.querySelector(
      `[popovertarget="${painel.id}"]:not([popovertargetaction])`,
    );
    if (!botao) return;
    const { left, top } = posicionarMenu(
      botao.getBoundingClientRect(),
      { largura: painel.offsetWidth, altura: painel.offsetHeight },
      { largura: window.innerWidth, altura: window.innerHeight },
    );
    painel.style.inset = "auto";
    painel.style.margin = "0";
    painel.style.left = `${left}px`;
    painel.style.top = `${top}px`;
  },
  true,
);
