"""Formulários do módulo atividades, com lista fechada de campos (ADR 0017).

Os formulários só colhem e convertem os dados; a regra fica nos serviços, que
devolvem `ErroDeRegra` para a view pôr no formulário.
"""

from datetime import datetime, time

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import TAMANHO_MAXIMO_TEXTO
from .servicos import (
    MAXIMO_DE_TEXTOS_POR_ATIVIDADE,
    TAMANHO_MAXIMO_IMAGEM,
    Categoria,
    DadosDeTexto,
)

FORMATO_DATA = "%Y-%m-%d"
FORMATO_HORA = "%H:%M"
HORA_DO_PRAZO = time(23, 59)
HORA_DA_ABERTURA = time(7, 0)


class FormularioDeTexto(forms.Form):
    """Um bloco de texto motivador. `origem` é o texto de que o bloco partiu."""

    origem = forms.IntegerField(required=False, widget=forms.HiddenInput)
    titulo = forms.CharField(label=_("Título do texto"), max_length=150, required=False)
    texto = forms.CharField(
        label=_("Texto"),
        required=False,
        max_length=TAMANHO_MAXIMO_TEXTO,
        widget=forms.Textarea(attrs={"rows": 6}),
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
    remover_imagem = forms.BooleanField(label=_("Remover a imagem"), required=False)

    def clean(self):
        dados = super().clean()
        if not dados.get("titulo"):
            self.add_error("titulo", _("Dê um título ao texto motivador."))
        return dados

    def dados(self) -> DadosDeTexto:
        limpos = self.cleaned_data
        return DadosDeTexto(
            origem=limpos.get("origem"),
            titulo=limpos.get("titulo") or "",
            texto=limpos.get("texto") or "",
            imagem=limpos.get("imagem"),
            imagem_descricao=limpos.get("imagem_descricao") or "",
            remover_imagem=bool(limpos.get("remover_imagem")),
        )


class BaseDeTextos(forms.BaseFormSet):
    def textos_escolhidos(self) -> list[DadosDeTexto]:
        """Os blocos que ficam, na ordem escolhida. Bloco novo e em branco não conta."""
        blocos = []
        for indice, formulario in enumerate(self.forms):
            limpos = formulario.cleaned_data
            if not limpos or limpos.get("DELETE"):
                continue
            ordem = limpos.get("ORDER")
            blocos.append((ordem if ordem is not None else len(self.forms), indice, formulario))
        return [formulario.dados() for _, _, formulario in sorted(blocos, key=lambda b: b[:2])]


ConjuntoDeTextos = forms.formset_factory(
    FormularioDeTexto,
    formset=BaseDeTextos,
    extra=0,
    can_order=True,
    can_delete=True,
    max_num=MAXIMO_DE_TEXTOS_POR_ATIVIDADE,
    validate_max=True,
    # Bloco tirado fica no envio marcado; o limite absoluto corta um envio forjado.
    absolute_max=MAXIMO_DE_TEXTOS_POR_ATIVIDADE * 3,
)


class DataEHora(forms.SplitDateTimeWidget):
    def __init__(self, dia, hora):
        super().__init__(
            date_attrs={"type": "date", "aria-label": dia},
            time_attrs={"type": "time", "aria-label": hora},
            date_format=FORMATO_DATA,
            time_format=FORMATO_HORA,
        )


class FormularioDeAtividade(forms.Form):
    AGORA = "agora"
    AGENDAR = "agendar"

    categoria = forms.ChoiceField(
        label=_("Temática"), choices=[("", _("Escolha a temática")), *Categoria.choices]
    )
    tema = forms.CharField(
        label=_("Tema da redação"),
        max_length=300,
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text=_("Escreva o tema como o aluno vai ler."),
    )
    abre = forms.ChoiceField(
        label=_("Abre"),
        choices=[(AGORA, _("Agora")), (AGENDAR, _("Agendar"))],
        widget=forms.RadioSelect,
        required=False,
        initial=AGORA,
    )
    inicio_em = forms.SplitDateTimeField(
        label=_("Início"),
        required=False,
        widget=DataEHora(_("Dia da abertura"), _("Hora da abertura")),
    )
    prazo_em = forms.SplitDateTimeField(
        label=_("Prazo"), widget=DataEHora(_("Dia do prazo"), _("Hora do prazo"))
    )
    turmas = forms.ModelMultipleChoiceField(
        label=_("Turmas"),
        queryset=None,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": _("Escolha ao menos uma turma.")},
    )

    def __init__(self, *args, turmas, iniciada=False, sem_categoria=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.iniciada = iniciada
        self.fields["turmas"].queryset = turmas
        if sem_categoria:
            # Atividade anterior à temática pode ser salva sem ela (ADR 0071).
            self.fields["categoria"].required = False
        if iniciada:
            # Depois do início o tema, o início e as turmas não mudam (ADR 0018).
            for nome in ("tema", "abre", "inicio_em", "turmas"):
                self.fields[nome].disabled = True
        if not self.is_bound:
            agora = timezone.localtime()
            self.initial.setdefault("inicio_em", datetime.combine(agora.date(), HORA_DA_ABERTURA))
            self.initial.setdefault("prazo_em", [None, HORA_DO_PRAZO])

    def clean(self):
        dados = super().clean()
        if (
            not self.iniciada
            and dados.get("abre") == self.AGENDAR
            and not dados.get("inicio_em")
            and "inicio_em" not in self.errors
        ):
            self.add_error("inicio_em", _("Diga o dia e a hora em que a atividade abre."))
        return dados

    def inicio_escolhido(self):
        """None quando a atividade abre agora."""
        if self.cleaned_data.get("abre") == self.AGENDAR:
            return self.cleaned_data["inicio_em"]
        return None
