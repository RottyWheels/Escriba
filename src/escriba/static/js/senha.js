// Botão "Mostrar" ao lado de cada campo de senha. Sem JavaScript o campo continua como é.
const textos = document.querySelector("script[data-mostrar-senha]").dataset;

for (const [indice, campo] of document.querySelectorAll('input[type="password"]').entries()) {
  const caixa = document.createElement("div");
  caixa.className = "senha-campo";
  const botao = document.createElement("button");
  botao.type = "button";
  botao.className = "botao botao--secundario";
  const acao = document.createElement("span");
  const resto = document.createElement("span");
  resto.className = "sr-only";
  resto.textContent = ` ${textos.senha}`;
  botao.append(acao, resto);
  botao.setAttribute("aria-controls", campo.id);
  // Com dois campos na tela, o rótulo diz de qual senha é o botão.
  const rotulo = campo.labels[0];
  if (rotulo) {
    rotulo.id ||= `rotulo-senha-${indice}`;
    botao.setAttribute("aria-describedby", rotulo.id);
  }

  function mostrar(visivel) {
    campo.type = visivel ? "text" : "password";
    acao.textContent = visivel ? textos.ocultar : textos.mostrar;
  }
  mostrar(false);
  botao.addEventListener("click", () => mostrar(campo.type === "password"));
  // Envia como senha, para o navegador não guardar o valor no histórico do campo.
  campo.form?.addEventListener("submit", () => mostrar(false));

  // Visível, o campo vira texto: sem correção ortográfica nem maiúscula automática.
  campo.spellcheck = false;
  campo.setAttribute("autocapitalize", "none");
  campo.before(caixa);
  caixa.append(campo, botao);
}
