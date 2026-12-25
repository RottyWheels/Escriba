// Telas de notas (ADR 0072). Sem JavaScript tudo continua legível: os gráficos têm tabela,
// os comentários ficam à vista e a tabela de alunos vem em ordem alfabética.

// Gráfico: cada ponto vira um botão que mostra o detalhe embaixo.
for (const grafico of document.querySelectorAll("[data-grafico]")) {
  const pontos = [...grafico.querySelectorAll("[data-ponto]")];
  function escolher(ponto) {
    for (const outro of pontos) outro.setAttribute("aria-pressed", String(outro === ponto));
    for (const detalhe of grafico.querySelectorAll("[data-detalhe]")) {
      detalhe.hidden = detalhe.dataset.detalhe !== ponto.dataset.ponto;
    }
  }
  for (const ponto of pontos) {
    ponto.removeAttribute("href");
    ponto.setAttribute("role", "button");
    ponto.setAttribute("tabindex", "0");
    ponto.addEventListener("click", () => escolher(ponto));
    ponto.addEventListener("keydown", (evento) => {
      if (evento.key !== "Enter" && evento.key !== " ") return;
      evento.preventDefault();
      escolher(ponto);
    });
  }
  if (pontos.length) escolher(pontos.at(-1));
}

// Redação corrigida: mostrar só um tipo de marcação.
const filtro = document.querySelector("[data-filtro]");
if (filtro) {
  const botoes = [...filtro.querySelectorAll("button")];
  for (const botao of botoes) {
    botao.addEventListener("click", () => {
      const tipo = botao.getAttribute("aria-pressed") === "true" ? null : botao.dataset.tipo;
      for (const outro of botoes) outro.setAttribute("aria-pressed", String(outro.dataset.tipo === tipo));
      for (const comentario of document.querySelectorAll(".comentario")) {
        comentario.hidden = tipo !== null && comentario.dataset.tipo !== tipo;
      }
      for (const marca of document.querySelectorAll(".leitura__texto :is(.marca, .area-pdf)")) {
        marca.classList.toggle("apagada", tipo !== null && !marca.classList.contains(`marca--${tipo}`));
      }
    });
  }
  filtro.hidden = false;
}

// Professor: buscar aluno e ordenar a tabela pelo título da coluna.
const secao = document.querySelector("[data-alunos]");
if (secao) {
  const corpo = secao.querySelector("tbody");
  const linhas = [...corpo.rows];
  const titulos = [...secao.querySelectorAll("thead th")];
  const nomes = new Intl.Collator("pt-BR");

  const busca = secao.querySelector("[data-busca]");
  busca.querySelector("input").addEventListener("input", (evento) => {
    const procurado = evento.target.value.trim().toLocaleLowerCase("pt-BR");
    for (const linha of linhas) {
      linha.hidden = !linha.cells[0].textContent.toLocaleLowerCase("pt-BR").includes(procurado);
    }
    secao.querySelector("[data-sem-resultado]").hidden = linhas.some((linha) => !linha.hidden);
  });
  busca.hidden = false;

  const valor = (linha, coluna) => {
    const celula = linha.cells[coluna];
    const numero = Number(celula.dataset.ordem ?? celula.textContent.trim());
    return Number.isNaN(numero) ? -1 : numero;
  };
  titulos.forEach((titulo, coluna) => {
    const botao = document.createElement("button");
    botao.type = "button";
    botao.className = "ordenar";
    botao.append(...titulo.childNodes);
    titulo.append(botao);
    botao.addEventListener("click", () => {
      const sentido = titulo.getAttribute("aria-sort") === "ascending" ? -1 : 1;
      for (const outro of titulos) outro.removeAttribute("aria-sort");
      titulo.setAttribute("aria-sort", sentido > 0 ? "ascending" : "descending");
      // Nome e tendência são texto; as outras colunas são notas.
      const texto = coluna === 0 || coluna === titulos.length - 1;
      linhas.sort((a, b) =>
        sentido *
        (texto
          ? nomes.compare(a.cells[coluna].textContent.trim(), b.cells[coluna].textContent.trim())
          : valor(a, coluna) - valor(b, coluna)),
      );
      corpo.append(...linhas);
    });
  });
}
