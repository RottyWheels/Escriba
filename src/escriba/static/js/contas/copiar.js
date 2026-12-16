// Botão "Copiar" do código de entrada da turma. Sem JavaScript ou sem a API de área de
// transferência, o botão não aparece e o código continua selecionável.
for (const caixa of document.querySelectorAll("[data-copiar]")) {
  if (!navigator.clipboard) continue;
  const aviso = caixa.querySelector('[role="status"]');
  caixa.querySelector("button").addEventListener("click", async () => {
    // Esvazia antes, para o leitor de tela anunciar de novo num segundo clique.
    aviso.textContent = "";
    try {
      await navigator.clipboard.writeText(caixa.dataset.copiar);
      aviso.textContent = caixa.dataset.copiado;
    } catch {
      aviso.textContent = caixa.dataset.falha;
    }
  });
  caixa.hidden = false;
}
