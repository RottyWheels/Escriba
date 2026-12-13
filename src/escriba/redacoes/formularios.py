"""Formulário de envio da redação, com lista fechada de campos (ADR 0017).

O formulário só colhe os dados; a regra fica no serviço `enviar()`, que devolve
`ErroDeRegra` para a view pôr no formulário.
"""

from django import forms

from .models import TAMANHO_MAXIMO_TEXTO, Formato


class FormularioDeRedacao(forms.Form):
    """Texto OU PDF (RF31). Os dois campos ficam na tela, sem JavaScript; vale o do
    formato escolhido."""

    formato = forms.ChoiceField(
        label="Como você vai enviar",
        choices=[(Formato.TEXTO, "Escrever aqui"), (Formato.PDF, "Enviar um PDF")],
        widget=forms.RadioSelect,
        initial=Formato.TEXTO,
    )
    texto = forms.CharField(
        label="Texto da redação",
        required=False,
        max_length=TAMANHO_MAXIMO_TEXTO,
        strip=False,
        widget=forms.Textarea(attrs={"rows": 20}),
        help_text=f"Até {TAMANHO_MAXIMO_TEXTO} caracteres.",
    )
    arquivo = forms.FileField(
        label="Arquivo PDF",
        required=False,
        widget=forms.FileInput(attrs={"accept": "application/pdf"}),
        help_text="Até 10 MB e 10 páginas, sem senha. Um PDF novo substitui o anterior.",
    )

    def clean(self):
        dados = super().clean()
        if dados.get("formato") == Formato.PDF and not dados.get("arquivo"):
            self.add_error("arquivo", "Escolha o arquivo PDF.")
        if dados.get("formato") == Formato.TEXTO and not (dados.get("texto") or "").strip():
            self.add_error("texto", "Escreva a redação antes de enviar.")
        return dados

    def envio(self) -> dict:
        """Argumentos do serviço `enviar()`: só o conteúdo do formato escolhido."""
        if self.cleaned_data["formato"] == Formato.PDF:
            return {"arquivo": self.cleaned_data["arquivo"]}
        return {"texto": self.cleaned_data["texto"]}
