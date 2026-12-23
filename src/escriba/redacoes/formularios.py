"""Formulário de envio da redação, com lista fechada de campos (ADR 0017).

O formulário só colhe os dados; a regra fica no serviço `enviar()`, que devolve
`ErroDeRegra` para a view pôr no formulário.
"""

from django import forms
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from .models import TAMANHO_MAXIMO_TEXTO, Formato
from .pdf import TAMANHO_MAXIMO_PDF


class FormularioDeRedacao(forms.Form):
    """Texto OU PDF (RF31). Os dois campos ficam na tela, sem JavaScript; vale o do
    formato escolhido."""

    formato = forms.ChoiceField(
        label=_("Como você vai enviar"),
        choices=[(Formato.TEXTO, _("Escrever aqui")), (Formato.PDF, _("Enviar um PDF"))],
        widget=forms.RadioSelect,
        initial=Formato.TEXTO,
    )
    texto = forms.CharField(
        label=_("Texto da redação"),
        required=False,
        max_length=TAMANHO_MAXIMO_TEXTO,
        strip=False,
        widget=forms.Textarea(attrs={"rows": 20}),
        help_text=format_lazy(_("Até {limite} caracteres."), limite=TAMANHO_MAXIMO_TEXTO),
    )
    arquivo = forms.FileField(
        label=_("Arquivo PDF"),
        required=False,
        widget=forms.FileInput(
            attrs={
                "accept": "application/pdf",
                "data-limite-bytes": TAMANHO_MAXIMO_PDF,
                "data-erro-limite": _(
                    "O PDF tem {tamanho} MB e o limite é {limite} MB. Escolha um arquivo menor."
                ),
            }
        ),
        help_text=_("Até 10 MB e 10 páginas, sem senha. Um PDF novo substitui o anterior."),
    )

    def clean(self):
        dados = super().clean()
        if dados.get("formato") == Formato.PDF and not dados.get("arquivo"):
            self.add_error(
                "arquivo", forms.ValidationError(_("Escolha o arquivo PDF."), code="sem_arquivo")
            )
        if dados.get("formato") == Formato.TEXTO and not (dados.get("texto") or "").strip():
            self.add_error(
                "texto",
                forms.ValidationError(
                    _("Escreva a redação antes de enviar."), code="redacao_vazia"
                ),
            )
        return dados

    def envio(self) -> dict:
        """Argumentos do serviço `enviar()`: só o conteúdo do formato escolhido."""
        if self.cleaned_data["formato"] == Formato.PDF:
            return {"arquivo": self.cleaned_data["arquivo"]}
        return {"texto": self.cleaned_data["texto"]}


class FormularioDeRascunho(forms.Form):
    """Só o texto. Vazio é aceito: apaga o rascunho (ADR 0050)."""

    # A sobra cobre o CRLF do navegador, que o serviço desfaz antes de medir.
    texto = forms.CharField(required=False, strip=False, max_length=TAMANHO_MAXIMO_TEXTO * 2)


class FormularioDePrazo(forms.Form):
    """O aluno e o novo prazo dele (ADR 0058)."""

    aluno = forms.ChoiceField(label=_("Aluno"))
    prazo_em = forms.DateTimeField(
        label=_("Novo prazo"),
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )

    def __init__(self, *args, alunos, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aluno"].choices = [("", _("Escolha o aluno"))] + [
            (str(aluno.pk), f"{aluno.nome} ({aluno.email})") for aluno in alunos
        ]
