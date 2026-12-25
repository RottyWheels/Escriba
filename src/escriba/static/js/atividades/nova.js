// Passos, blocos de texto e datas da tela de atividade (ADR 0071). Sem JavaScript o
// formulário aparece inteiro e continua funcionando. Sem textos aqui (ADR 0025): as
// frases vêm dos atributos data-* do formulário.

import { diasEntre, hoje, partesDoDia, preencher, somarDias } from "./datas.js";

const formulario = document.querySelector("form[data-atividade]");
const textos = formulario.dataset;
const localidade = document.documentElement.lang || "pt-BR";
const um = (seletor, raiz = formulario) => raiz.querySelector(seletor);
const varios = (seletor, raiz = formulario) => [...raiz.querySelectorAll(seletor)];
const campo = (nome) => formulario.elements.namedItem(nome);
const blocos = um("[data-blocos]");
const anuncio = um("[data-anuncio]");

varios("[data-com-js]").forEach((elemento) => (elemento.hidden = false));

// ---------------------------------------------------------------- blocos de texto
const apagado = (bloco) => um('input[name$="-DELETE"]', bloco).checked;
const ativos = () => varios("[data-bloco]", blocos).filter((bloco) => !apagado(bloco));

function numerar() {
  const lista = ativos();
  lista.forEach((bloco, i) => {
    um("[data-numero]", bloco).textContent = i + 1;
    um("[data-ordem]", bloco).value = i + 1;
    um("[data-subir]", bloco).disabled = i === 0;
    um("[data-descer]", bloco).disabled = i === lista.length - 1;
  });
  const total = campo("textos-TOTAL_FORMS");
  um("[data-adicionar]").disabled =
    lista.length >= Number(campo("textos-MAX_NUM_FORMS").value) ||
    Number(total.value) >= 3 * Number(campo("textos-MAX_NUM_FORMS").value);
}

function prepararBloco(bloco) {
  varios("[data-sem-js]", bloco).forEach((elemento) => (elemento.hidden = true));
  bloco.hidden = apagado(bloco);
}

function adicionar() {
  const total = campo("textos-TOTAL_FORMS");
  const copia = um("template[data-modelo]").content.cloneNode(true);
  for (const elemento of copia.querySelectorAll("*")) {
    for (const atributo of ["name", "id", "for", "aria-describedby"]) {
      const valor = elemento.getAttribute(atributo);
      if (valor) elemento.setAttribute(atributo, valor.replaceAll("__prefix__", total.value));
    }
  }
  const bloco = copia.querySelector("[data-bloco]");
  total.value = Number(total.value) + 1;
  blocos.append(copia);
  varios("[data-com-js]", bloco).forEach((elemento) => (elemento.hidden = false));
  prepararBloco(bloco);
  um("input[type=file]", bloco).dispatchEvent(new Event("arquivo-novo", { bubbles: true }));
  numerar();
  anuncio.textContent = anuncio.dataset.adicionado;
  um('input[name$="-titulo"]', bloco).focus();
}

um("[data-adicionar]").addEventListener("click", adicionar);

blocos.addEventListener("click", (evento) => {
  const botao = evento.target.closest("button");
  const bloco = evento.target.closest("[data-bloco]");
  if (!botao || !bloco) return;
  const lista = ativos();
  const i = lista.indexOf(bloco);
  if (botao.matches("[data-tirar]")) {
    um('input[name$="-DELETE"]', bloco).checked = true;
    bloco.hidden = true;
    anuncio.textContent = anuncio.dataset.tirado;
    um("[data-adicionar]").focus();
  } else if (botao.matches("[data-subir]") && i > 0) {
    lista[i - 1].before(bloco);
    anuncio.textContent = anuncio.dataset.movido;
    botao.focus();
  } else if (botao.matches("[data-descer]") && i < lista.length - 1) {
    lista[i + 1].after(bloco);
    anuncio.textContent = anuncio.dataset.movido;
    botao.focus();
  }
  numerar();
  atualizar();
});

varios("[data-bloco]", blocos).forEach(prepararBloco);
numerar();

// ---------------------------------------------------------------- o que falta
const valor = (bloco, fim) => um(`[name$="-${fim}"]`, bloco)?.value.trim() ?? "";

function temImagem(bloco) {
  const atual = um("[data-imagem-atual]", bloco);
  const remover = um('[name$="-remover_imagem"]', bloco);
  return um("input[type=file]", bloco).files.length > 0 || Boolean(atual && !remover.checked);
}

function faltaNoTema() {
  const falta = [];
  if (!campo("tema").value.trim()) falta.push(textos.faltaTema);
  if (textos.passos && !campo("categoria").value) falta.push(textos.faltaCategoria);
  const lista = ativos();
  if (!lista.length) falta.push(textos.faltaTextos);
  lista.forEach((bloco, i) => {
    const n = i + 1;
    if (!valor(bloco, "titulo")) falta.push(preencher(textos.faltaTitulo, { n }));
    if (!valor(bloco, "texto") && !temImagem(bloco)) {
      falta.push(preencher(textos.faltaConteudo, { n }));
    }
    if (temImagem(bloco) && !valor(bloco, "imagem_descricao")) {
      falta.push(preencher(textos.faltaDescricao, { n }));
    }
  });
  return falta;
}

const turmasMarcadas = () => varios('input[name="turmas"]:checked');
const agendada = () => varios('input[name="abre"]').find((r) => r.checked)?.value === "agendar";

function faltaNoQuando() {
  const falta = [];
  if (!turmasMarcadas().length) falta.push(textos.faltaTurma);
  if (agendada() && !(campo("inicio_em_0").value && campo("inicio_em_1").value)) {
    falta.push(textos.faltaAbre);
  }
  if (!(campo("prazo_em_0").value && campo("prazo_em_1").value)) falta.push(textos.faltaPrazo);
  return falta;
}

function mostrarFalta(elemento, mensagem) {
  elemento.textContent = mensagem;
  elemento.hidden = !mensagem;
}

const emFrase = (falta) =>
  falta.length ? preencher(textos.falta, { lista: falta.join(", ") }) : "";

function excessoDeImagens() {
  const soma = ativos()
    .map((bloco) => um("input[type=file]", bloco).files[0]?.size ?? 0)
    .reduce((a, b) => a + b, 0);
  return soma > Number(textos.limiteTotal) ? textos.erroTotal : "";
}

// ---------------------------------------------------------------- datas e resumo
function folhinha(nome, dia) {
  const folha = um(`[data-folhinha="${nome}"]`);
  const partes = dia ? partesDoDia(dia, localidade) : { mes: "—", dia: "?", semana: "—" };
  um(".folhinha__mes", folha).textContent = partes.mes;
  um(".folhinha__dia", folha).textContent = partes.dia;
  um(".folhinha__semana", folha).textContent = partes.semana;
}

const diaDeAbertura = () => (agendada() ? campo("inicio_em_0").value : hoje());

function contar(n, umSo, muitos) {
  return n === 1 ? umSo : preencher(muitos, { n });
}

function atualizar() {
  um("[data-agendar]").hidden = !agendada();
  const abre = diaDeAbertura();
  const prazo = campo("prazo_em_0").value;
  const hora = campo("prazo_em_1").value;
  folhinha("abre", abre);
  folhinha("prazo", prazo);
  const dias = abre && prazo ? diasEntre(abre, prazo) : 0;
  um("[data-duracao]").textContent =
    dias > 0 ? contar(dias, textos.diaUm, textos.dias) : "→";
  varios("[data-atalho]").forEach((botao) =>
    botao.setAttribute("aria-pressed", String(dias === Number(botao.dataset.atalho))),
  );
  const partes = prazo ? partesDoDia(prazo, localidade) : null;
  um("[data-frase-prazo]").textContent =
    partes && hora ? preencher(textos.frase, { dia: partes.porExtenso, hora }) : "";

  const quantos = contar(ativos().length, textos.textoUm, textos.textos);
  const resumo = [quantos];
  const turmas = turmasMarcadas().length;
  if (turmas) resumo.push(contar(turmas, textos.turmaUm, textos.turmas));
  if (partes && hora) resumo.push(preencher(textos.resumoPrazo, { dia: partes.curto, hora }));
  um("[data-resumo]").textContent = resumo.join(" · ");

  if (textos.passos) {
    const categoria = campo("categoria");
    um("[data-resumo-categoria]").textContent = categoria.value
      ? categoria.selectedOptions[0].textContent
      : "";
    um("[data-resumo-tema]").textContent = campo("tema").value.trim();
    um("[data-resumo-textos]").textContent = quantos;
  }
}

varios("[data-atalho]").forEach((botao) =>
  botao.addEventListener("click", () => {
    const base = diaDeAbertura() || hoje();
    campo("prazo_em_0").value = somarDias(base, Number(botao.dataset.atalho));
    if (!campo("prazo_em_1").value) campo("prazo_em_1").value = "23:59";
    atualizar();
  }),
);
formulario.addEventListener("input", atualizar);
formulario.addEventListener("change", atualizar);

// ---------------------------------------------------------------- passos
const PASSOS = ["escrever", "quando"];
let passo = textos.passos;

function mostrar(nome, { focar = true } = {}) {
  passo = nome;
  for (const outro of PASSOS) um(`[data-passo="${outro}"]`).hidden = outro !== nome;
  um("[data-barra]").hidden = nome !== "quando";
  for (const item of document.querySelectorAll("[data-trilha]")) {
    if (item.dataset.trilha === nome) item.setAttribute("aria-current", "step");
    else item.removeAttribute("aria-current");
  }
  atualizar();
  if (focar) um(`[data-passo="${nome}"] h2`).focus();
}

if (textos.passos) {
  const doEndereco = location.hash.slice(1);
  const inicial =
    !("comErros" in textos) && PASSOS.includes(doEndereco) ? doEndereco : textos.passos;
  history.replaceState(null, "", `#${inicial}`);
  mostrar(inicial, { focar: false });
  window.addEventListener("hashchange", () => {
    const nome = location.hash.slice(1);
    if (PASSOS.includes(nome)) mostrar(nome);
  });
  um("[data-continuar]").addEventListener("click", () => {
    const mensagem = emFrase(faltaNoTema()) || excessoDeImagens();
    mostrarFalta(um("[data-falta-escrever]"), mensagem);
    if (!mensagem) location.hash = "quando";
  });
} else {
  atualizar();
}

formulario.addEventListener("submit", (evento) => {
  // Enter num campo do tema leva ao passo seguinte, sem criar nada.
  if (passo === "escrever") {
    evento.preventDefault();
    um("[data-continuar]").click();
    return;
  }
  const mensagem = emFrase([...faltaNoTema(), ...faltaNoQuando()]) || excessoDeImagens();
  mostrarFalta(um("[data-falta-final]"), mensagem);
  if (mensagem) evento.preventDefault();
});

// ---------------------------------------------------------------- como o aluno vê
const previa = document.querySelector("[data-previa]");
let enderecos = [];

um("[data-ver-aluno]")?.addEventListener("click", () => {
  um("#titulo-previa", previa).textContent = campo("tema").value.trim();
  const alvo = um("[data-previa-textos]", previa);
  alvo.replaceChildren();
  ativos().forEach((bloco, i) => {
    const titulo = document.createElement("h3");
    titulo.className = "titulo-3 mt-4";
    titulo.textContent = preencher(textos.tituloPrevia, {
      n: i + 1,
      titulo: valor(bloco, "titulo"),
    });
    alvo.append(titulo);
    for (const trecho of valor(bloco, "texto").split(/\n\s*\n/).filter(Boolean)) {
      const paragrafo = document.createElement("p");
      paragrafo.className = "previa__paragrafo";
      paragrafo.textContent = trecho;
      alvo.append(paragrafo);
    }
    if (temImagem(bloco)) {
      const arquivo = um("input[type=file]", bloco).files[0];
      const imagem = document.createElement("img");
      imagem.className = "bloco-texto__imagem";
      imagem.alt = valor(bloco, "imagem_descricao");
      if (arquivo) {
        imagem.src = URL.createObjectURL(arquivo);
        enderecos.push(imagem.src);
      } else {
        imagem.src = um("[data-imagem-atual] img", bloco).src;
      }
      alvo.append(imagem);
    }
  });
  previa.showModal();
});

previa.addEventListener("close", () => {
  enderecos.forEach((endereco) => URL.revokeObjectURL(endereco));
  enderecos = [];
});
