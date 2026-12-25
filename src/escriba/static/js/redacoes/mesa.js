// Tela de escrita: abas do material de apoio, recolher no celular e esconder no
// computador. Sem JavaScript, tudo fica visível e estes botões não aparecem.
const mesa = document.querySelector("[data-mesa]");
if (mesa) iniciar(mesa);

function iniciar(mesa) {
  const apoio = mesa.querySelector("[data-apoio]");

  const abrir = apoio.querySelector("[data-abrir]");
  abrir.hidden = false;
  apoio.classList.add("escrita-apoio--fechado");
  abrir.addEventListener("click", () => {
    const fechado = apoio.classList.toggle("escrita-apoio--fechado");
    abrir.setAttribute("aria-expanded", String(!fechado));
  });

  const esconder = mesa.querySelector("[data-esconder]");
  const textoEsconder = esconder.textContent;
  esconder.hidden = false;
  esconder.addEventListener("click", () => {
    const escondido = mesa.classList.toggle("escrita--foco");
    esconder.setAttribute("aria-pressed", String(escondido));
    esconder.textContent = escondido ? esconder.dataset.mostrar : textoEsconder;
  });

  const lista = apoio.querySelector("[data-abas]");
  if (!lista) return;
  const abas = [...lista.querySelectorAll('[role="tab"]')];
  const paineis = abas.map((aba) => document.getElementById(aba.getAttribute("aria-controls")));
  lista.hidden = false;
  paineis.forEach((painel, i) => {
    painel.setAttribute("role", "tabpanel");
    painel.setAttribute("aria-labelledby", abas[i].id);
    painel.querySelector(".escrita-apoio__titulo").classList.add("sr-only");
  });
  function escolher(indice) {
    abas.forEach((aba, i) => {
      aba.setAttribute("aria-selected", String(i === indice));
      aba.tabIndex = i === indice ? 0 : -1;
      paineis[i].hidden = i !== indice;
    });
  }
  abas.forEach((aba, i) => {
    aba.addEventListener("click", () => escolher(i));
    // Setas entre as abas (padrão de abas da ARIA).
    aba.addEventListener("keydown", (evento) => {
      const passo = { ArrowRight: 1, ArrowLeft: -1 }[evento.key];
      if (!passo) return;
      evento.preventDefault();
      const proxima = (i + passo + abas.length) % abas.length;
      escolher(proxima);
      abas[proxima].focus();
    });
  });
  escolher(0);
}
