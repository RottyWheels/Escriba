// Tela de envio: contador de palavras e linhas e rascunho automático (ADR 0050).
// Sem JavaScript, o botão "Salvar rascunho" continua funcionando.
import { LIMITE_DE_LINHAS, contarPalavras, estimarLinhas } from "./contagem.js";

const PAUSA = 2000; // salva quando a escrita para por 2 s...
const MAXIMO_SEM_SALVAR = 10000; // ...e no máximo a cada 10 s de escrita contínua.
const NOVA_TENTATIVA = 15000;

const caixa = document.querySelector("[data-rascunho]");
if (caixa) iniciar(caixa);

function iniciar(caixa) {
  const campo = caixa.querySelector("textarea");
  const formulario = campo.form;
  const contador = caixa.querySelector("[data-contador]");
  const estado = caixa.querySelector("[data-estado]");
  const alerta = caixa.querySelector("[data-alerta]");
  const entrar = caixa.querySelector("[data-entrar]");
  const progresso = caixa.querySelector("[data-progresso]");

  let salvo = campo.value; // o que o servidor já tem
  let pausa;
  let prazo;
  let gravando = false;
  let enviando = false; // o formulário está sendo enviado: nada mais é salvo

  // Ao recarregar, a página nova pode ser pedida antes de o servidor gravar o que a
  // antiga mandou. A aba guarda esse resto e o devolve ao campo.
  const chave = `escriba:rascunho:${caixa.dataset.autor}:${caixa.dataset.rascunho}`;
  const guardado = sessionStorage.getItem(chave);
  sessionStorage.removeItem(chave);
  const recarregou = performance.getEntriesByType("navigation")[0]?.type === "reload";
  if (recarregou && guardado !== null && guardado !== campo.value) {
    campo.value = guardado;
    agendar(0);
  }

  function contar() {
    const linhas = estimarLinhas(campo.value);
    const excesso = linhas > LIMITE_DE_LINHAS;
    progresso.value = Math.min(linhas, LIMITE_DE_LINHAS);
    progresso.classList.toggle("escrita-progresso--excesso", excesso);
    contador.textContent = [
      caixa.dataset.linhas.replace("{n}", linhas).replace("{limite}", LIMITE_DE_LINHAS),
      caixa.dataset.palavras.replace("{n}", contarPalavras(campo.value)),
    ].join(" ");
    avisar("excesso", excesso ? caixa.dataset.excesso.replace("{limite}", LIMITE_DE_LINHAS) : "");
  }

  // Uma região só, anunciada pelo leitor de tela apenas quando a mensagem muda. A falha
  // ao salvar tem prioridade sobre o excesso de linhas.
  const avisos = { falha: "", excesso: "" };
  function avisar(tipo, texto) {
    avisos[tipo] = texto;
    const atual = avisos.falha || avisos.excesso;
    if (alerta.textContent !== atual) alerta.textContent = atual;
  }

  function agendar(espera = PAUSA) {
    clearTimeout(pausa);
    pausa = setTimeout(salvar, espera);
    prazo ??= setTimeout(salvar, MAXIMO_SEM_SALVAR);
  }

  function corpo(texto) {
    const dados = new FormData();
    // O cookie vem primeiro: ele muda quando a pessoa entra de novo em outra aba.
    const cookie = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    dados.set("csrfmiddlewaretoken", cookie?.[1] ?? formulario.csrfmiddlewaretoken.value);
    dados.set("autor", caixa.dataset.autor);
    dados.set("texto", texto);
    return dados;
  }

  function requisicao(texto, extra = {}) {
    return fetch(caixa.dataset.rascunho, {
      method: "POST",
      body: corpo(texto),
      headers: { Accept: "application/json" },
      redirect: "manual", // o redirecionamento para o login significa sessão encerrada
      ...extra,
    });
  }

  async function salvar() {
    clearTimeout(pausa);
    clearTimeout(prazo);
    prazo = undefined;
    if (enviando || campo.value === salvo) return;
    if (gravando) return agendar();
    gravando = true;
    const texto = campo.value;
    estado.textContent = caixa.dataset.salvando;
    let resposta;
    let dados = {};
    try {
      resposta = await requisicao(texto);
      if (resposta.headers.get("Content-Type")?.startsWith("application/json")) {
        dados = await resposta.json();
      }
    } catch {
      resposta = undefined;
    }
    gravando = false;

    if (resposta?.ok) {
      salvo = texto;
      entrar.hidden = true;
      avisar("falha", "");
      estado.textContent = dados.salvo_em
        ? caixa.dataset.salvo.replace("{hora}", dados.salvo_em)
        : caixa.dataset.semPendencia;
      if (campo.value !== salvo) agendar();
      return;
    }
    estado.textContent = "";
    // Sem sessão, o servidor redireciona para o login; 403 é o token que mudou ou outra
    // conta aberta neste navegador.
    const semSessao = resposta?.type === "opaqueredirect" || resposta?.status === 403;
    entrar.hidden = !semSessao;
    avisar("falha", semSessao ? caixa.dataset.sessao : (dados.erro ?? caixa.dataset.falha));
    // Recusa do servidor (prazo encerrado, por exemplo) não melhora insistindo.
    if (!dados.erro) agendar(NOVA_TENTATIVA);
  }

  campo.addEventListener("input", () => {
    contar();
    agendar();
  });

  // Aba fechada ou escondida antes da pausa: manda o que falta. O keepalive deixa o
  // pedido terminar depois que a página some.
  function descarregar() {
    if (enviando || campo.value === salvo) return;
    sessionStorage.setItem(chave, campo.value);
    requisicao(campo.value, { keepalive: true }).catch(() => {});
  }
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") salvar();
  });
  window.addEventListener("pagehide", descarregar);
  // Só quando salvar falhou é que o navegador pergunta antes de fechar.
  window.addEventListener("beforeunload", (evento) => {
    if (!enviando && avisos.falha && campo.value !== salvo) evento.preventDefault();
  });

  formulario.addEventListener("submit", (evento) => {
    // "Salvar rascunho" com JavaScript salva sem sair da página.
    if (evento.submitter?.formAction.endsWith(caixa.dataset.rascunho)) {
      evento.preventDefault();
      salvo = null;
      salvar();
      return;
    }
    parar();
  });
  // Sair: manda o que falta enquanto há sessão e não guarda mais nada na aba. O `sair.js`
  // apaga o que já estava guardado.
  for (const saida of document.querySelectorAll("form[data-sair]")) {
    saida.addEventListener("submit", () => {
      if (!enviando && campo.value !== salvo) {
        requisicao(campo.value, { keepalive: true }).catch(() => {});
      }
      parar();
    });
  }
  // Descartar também encerra: a saída da página não pode recriar o rascunho.
  document.querySelector("[data-descartar]")?.addEventListener("submit", parar);

  function parar() {
    enviando = true;
    clearTimeout(pausa);
    clearTimeout(prazo);
  }
  // Voltar pelo histórico reaproveita a página: a gravação precisa religar.
  window.addEventListener("pageshow", () => {
    enviando = false;
    contar();
  });

  contador.hidden = false;
  progresso.hidden = false;
  campo.setAttribute(
    "aria-describedby",
    `${campo.getAttribute("aria-describedby") ?? ""} ${contador.id}`.trim(),
  );
  contar();
}
