// Ao sair, apaga os textos de redação guardados nesta aba (ADR 0067). Vale também onde o
// navegador não atende ao cabeçalho Clear-Site-Data.
for (const formulario of document.querySelectorAll("form[data-sair]")) {
  formulario.addEventListener("submit", () => {
    for (const chave of Object.keys(sessionStorage)) {
      if (chave.startsWith("escriba:rascunho:")) sessionStorage.removeItem(chave);
    }
  });
}
