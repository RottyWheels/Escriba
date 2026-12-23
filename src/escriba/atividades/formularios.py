"""Formulários do módulo atividades, com lista fechada de campos (ADR 0017).

Os formulários só colhem e convertem os dados; a regra fica nos serviços, que
devolvem `ErroDeRegra` para a view pôr no formulário.
"""

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import TAMANHO_MAXIMO_TEXTO
from .servicos import TAMANHO_MAXIMO_IMAGEM

FORMATO_DATA_HORA = "%Y-%m-%dT%H:%M"


class FormularioDeTexto(forms.Form):
    titulo = forms.CharField(label=_("Título"), max_length=150)
    texto = forms.CharField(
        label=_("Texto"),
        required=False,
        max_length=TAMANHO_MAXIMO_TEXTO,
        widget=forms.Textarea(attrs={"rows": 10}),
        help_text=_("Texto simples. Pode deixar em branco se enviar uma imagem."),
    )
    imagem = forms.FileField(
        label=_("Imagem"),
        required=False,
        widget=forms.FileInput(
            attrs={
                "accept": "image/png,image/jpeg,image/webp",
                "data-limite-bytes": TAMANHO_MAXIMO_IMAGEM,
                "data-erro-limite": _(
                    "A imagem tem {tamanho} MB e o limite é {limite} MB. Escolha um arquivo menor."
                ),
            }
        ),
        help_text=_("PNG, JPEG ou WebP, até 5 MB. Opcional."),
    )
    imagem_descricao = forms.CharField(
        label=_("Descrição da imagem"),
        required=False,
        max_length=500,
        help_text=_("Obrigatória com imagem: é o que o leitor de tela lê para quem não a vê."),
    )

    def __init__(self, *args, tem_imagem: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        if tem_imagem:
            self.fields["remover_imagem"] = forms.BooleanField(
                label=_("Remover a imagem atual"), required=False
            )
            self.fields["imagem"].help_text = _(
                "Envie outra só para trocar a atual. PNG, JPEG ou WebP, até 5 MB."
            )


class EntradaDeDataHora(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, attrs=None):
        super().__init__(attrs, format=FORMATO_DATA_HORA)


class FormularioDeAtividade(forms.Form):
    """Textos: cada texto do banco ganha um campo de posição; em branco fica de fora.
    Assim a ordem é escolhida em HTML simples, sem JavaScript."""

    tema = forms.CharField(label=_("Tema"), max_length=300)
    inicio_em = forms.DateTimeField(label=_("Início"), widget=EntradaDeDataHora())
    prazo_em = forms.DateTimeField(label=_("Prazo"), widget=EntradaDeDataHora())
    turmas = forms.ModelMultipleChoiceField(
        label=_("Turmas"),
        queryset=None,
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Só as suas turmas ativas."),
    )

    def __init__(self, *args, turmas, textos, posicoes=None, iniciada=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["turmas"].queryset = turmas
        self.textos = list(textos)
        posicoes = posicoes or {}
        for texto in self.textos:
            self.fields[f"texto_{texto.pk}"] = forms.IntegerField(
                label=texto.titulo,
                required=False,
                min_value=1,
                max_value=len(self.textos),
                initial=posicoes.get(texto.pk),
                help_text=_("Posição na atividade (1 é o primeiro). Em branco: fica de fora."),
            )
        if iniciada:
            # Depois do início só o prazo e os textos mudam (ADR 0018, regra decidida 3).
            for nome in ("tema", "inicio_em", "turmas"):
                self.fields[nome].disabled = True
                self.fields[nome].help_text = _("A atividade já começou: este campo não muda mais.")

    def campos_de_texto(self):
        return [self[f"texto_{texto.pk}"] for texto in self.textos]

    def textos_escolhidos(self):
        """Textos marcados, na ordem das posições (empate: ordem do banco)."""
        escolhidos = [
            (self.cleaned_data[f"texto_{texto.pk}"], indice, texto)
            for indice, texto in enumerate(self.textos)
            if self.cleaned_data.get(f"texto_{texto.pk}") is not None
        ]
        return [texto for _, _, texto in sorted(escolhidos, key=lambda item: item[:2])]
