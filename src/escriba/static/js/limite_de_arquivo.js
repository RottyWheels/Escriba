// Recusa no navegador o arquivo acima do limite, antes do envio (ADR 0060).
// É só conforto: quem decide continua sendo o servidor. Sem textos aqui (ADR 0025).

/** Tamanho em MB, com uma casa, sempre para cima: 10 MB e 1 byte aparece como 10,1. */
export function emMegabytes(bytes, localidade = "pt-BR") {
  const decimos = Math.ceil((bytes * 10) / (1024 * 1024));
  return (decimos / 10).toLocaleString(localidade, { maximumFractionDigits: 1 });
}

export function mensagemDeExcesso(modelo, tamanho, limite) {
  return modelo.replace("{tamanho}", emMegabytes(tamanho)).replace("{limite}", emMegabytes(limite));
}

function vigiar(campo) {
  const limite = Number(campo.dataset.limiteBytes);
  const erro = document.createElement("p");
  erro.className = "campo__erro";
  erro.id = `${campo.id}_limite`;
  erro.setAttribute("role", "alert");
  campo.after(erro);
  const descricao = campo.getAttribute("aria-describedby") ?? "";
  campo.setAttribute("aria-describedby", `${descricao} ${erro.id}`.trim());

  function conferir() {
    const arquivo = campo.files[0];
    if (!arquivo) return;
    const grande = arquivo.size > limite;
    erro.textContent = grande
      ? mensagemDeExcesso(campo.dataset.erroLimite, arquivo.size, limite)
      : "";
    // Sem a escolha, nada grande demais sai do navegador.
    if (grande) campo.value = "";
    if (grande) campo.setAttribute("aria-invalid", "true");
    else campo.removeAttribute("aria-invalid");
    campo.closest(".campo")?.classList.toggle("campo--erro", grande);
  }

  campo.addEventListener("change", conferir);
  conferir();
}

if (typeof document !== "undefined") {
  document.querySelectorAll("input[type=file][data-limite-bytes]").forEach(vigiar);
  // Campos criados depois, como um bloco de texto novo (ADR 0071).
  document.addEventListener("arquivo-novo", (evento) => vigiar(evento.target));
}
