// Interações do painel (ADR 0059). Sem JavaScript, tudo aparece aberto e os controles
// são links para os blocos da página. Os textos vêm do servidor.

// Um bloco por vez: [data-mostra] escolhe qual aparece. Com data-recolhivel, escolher
// o que já está aberto fecha.
for (const grupo of document.querySelectorAll("[data-seletor]")) {
  const controles = [...grupo.querySelectorAll("[data-mostra]")];
  const recolhivel = grupo.hasAttribute("data-recolhivel");
  const estado = recolhivel ? "aria-expanded" : "aria-pressed";
  let aberto = grupo.dataset.inicial;

  const desenhar = () => {
    for (const controle of controles) {
      const id = controle.dataset.mostra;
      controle.setAttribute(estado, String(id === aberto));
      document.getElementById(id).hidden = id !== aberto;
    }
  };

  for (const controle of controles) {
    controle.setAttribute("role", "button");
    controle.setAttribute("aria-controls", controle.dataset.mostra);
    const escolher = (evento) => {
      evento.preventDefault();
      const id = controle.dataset.mostra;
      aberto = recolhivel && aberto === id ? "" : id;
      desenhar();
    };
    controle.addEventListener("click", escolher);
    // Com role="button", a barra de espaço também aciona.
    controle.addEventListener("keydown", (evento) => {
      if (evento.key === " ") escolher(evento);
    });
  }
  desenhar();
}

// Filtro por turma da lista de redações.
for (const grupo of document.querySelectorAll("[data-filtro-grupo]")) {
  const chips = grupo.querySelector("[data-chips]");
  if (!chips) continue;
  const botoes = [...chips.querySelectorAll("[data-filtro]")];
  const itens = grupo.querySelectorAll("[data-item-filtro]");
  for (const botao of botoes) {
    botao.addEventListener("click", () => {
      for (const outro of botoes) outro.setAttribute("aria-pressed", String(outro === botao));
      for (const item of itens) {
        item.hidden = botao.dataset.filtro !== "" && item.dataset.itemFiltro !== botao.dataset.filtro;
      }
    });
  }
  chips.hidden = false;
}

// Busca "Ir para": esconde os atalhos que não combinam com o que foi digitado.
const campo = document.querySelector("[data-busca-campo]");
if (campo) {
  const entrada = campo.querySelector("input");
  const vazio = document.querySelector("[data-busca-vazio]");
  const semAcento = (texto) => texto.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

  const filtrar = () => {
    const termo = semAcento(entrada.value.trim());
    let achados = 0;
    for (const grupo of document.querySelectorAll("[data-busca-grupo]")) {
      let noGrupo = 0;
      for (const item of grupo.querySelectorAll("[data-busca-texto]")) {
        item.hidden = !semAcento(item.dataset.buscaTexto).includes(termo);
        if (!item.hidden) noGrupo += 1;
      }
      grupo.hidden = noGrupo === 0;
      achados += noGrupo;
    }
    vazio.hidden = achados > 0;
  };

  entrada.addEventListener("input", filtrar);
  vazio.querySelector("button").addEventListener("click", () => {
    entrada.value = "";
    filtrar();
    entrada.focus();
  });
  campo.hidden = false;
}
