from django import forms
from django.utils.translation import gettext_lazy as _

from .abuso import SANCOES_DO_ABUSO_GRAVE
from .models import (
    TAMANHO_MAXIMO_MOTIVO,
    TAMANHO_MAXIMO_RESPOSTA,
    TAMANHO_MAXIMO_TEXTO,
    TAMANHO_PROTOCOLO,
    Criterio,
    Sancao,
    Status,
    Tipo,
)


class FormularioDeDenuncia(forms.Form):
    """RF36. Quem tem conta não preenche nome nem email: vêm da conta."""

    tipo = forms.ChoiceField(
        label=_("Assunto"), choices=Tipo.choices, widget=forms.RadioSelect, initial=Tipo.VIOLACAO
    )
    texto = forms.CharField(
        label=_("O que aconteceu?"),
        max_length=TAMANHO_MAXIMO_TEXTO,
        widget=forms.Textarea(attrs={"rows": 8}),
        help_text=_(
            "Conte com suas palavras: o que aconteceu, onde e quando. Para pedir acesso aos "
            "dados ou a exclusão de uma conta, diga de qual conta se trata."
        ),
    )
    protocolo_do_caso = forms.CharField(
        label=_("Protocolo da sanção"),
        max_length=TAMANHO_PROTOCOLO,
        required=False,
        help_text=_("Só para recurso: o protocolo que veio no aviso da sanção."),
    )
    nome = forms.CharField(label=_("Seu nome"), max_length=150)
    email = forms.EmailField(label=_("Seu email"), help_text=_("A resposta vai para este email."))
    # Armadilha para robôs: fica escondida de quem usa o site e precisa vir vazia.
    site = forms.CharField(label=_("Deixe este campo em branco"), required=False)

    def __init__(self, *args, com_conta: bool, **kwargs):
        super().__init__(*args, **kwargs)
        if com_conta:
            del self.fields["nome"]
            del self.fields["email"]

    def clean(self):
        dados = super().clean()
        if dados.get("tipo") == Tipo.RECURSO and not dados.get("protocolo_do_caso"):
            self.add_error("protocolo_do_caso", _("Informe o protocolo da sanção."))
        return dados

    @property
    def e_robo(self) -> bool:
        return bool(self.cleaned_data.get("site"))


class FormularioDeResposta(forms.Form):
    resposta = forms.CharField(
        label=_("Resposta"),
        max_length=TAMANHO_MAXIMO_RESPOSTA,
        widget=forms.Textarea(attrs={"rows": 8}),
        help_text=_("Vai por email para quem enviou e aparece para quem tem conta."),
    )


class FiltroDaFila(forms.Form):
    status = forms.ChoiceField(
        label=_("Situação"),
        choices=[("", _("Todas")), *Status.choices],
        required=False,
    )


class FormularioDeBuscaDeConta(forms.Form):
    termo = forms.CharField(
        label=_("Email, matrícula ou SIAPE da conta"),
        max_length=254,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )


class FormularioDeCorrecaoDeDados(forms.Form):
    """Nome e matrícula (SIAPE) de uma conta, corrigidos a pedido (LGPD, ADR 0030)."""

    nome = forms.CharField(label=_("Nome completo"), max_length=150)
    matricula = forms.CharField(label=_("Matrícula ou SIAPE"), max_length=20)


class FormularioDeExclusaoAPedido(forms.Form):
    email = forms.CharField(
        label=_("Digite o email da conta para confirmar"),
        max_length=254,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    confirmo = forms.BooleanField(
        label=_("Confirmei quem fez o pedido e sei que a exclusão não pode ser desfeita")
    )

    def __init__(self, *args, conta, **kwargs):
        super().__init__(*args, **kwargs)
        self.conta = conta

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if email != self.conta.email:
            raise forms.ValidationError(
                _("O email não confere com o da conta."), code="email_diferente"
            )
        return email


class FormularioDeCaso(forms.Form):
    """Abertura de um caso de abuso (ADR 0061)."""

    criterio = forms.ChoiceField(label=_("Critério"), choices=Criterio.choices)
    motivo = forms.CharField(
        label=_("Motivo"),
        max_length=TAMANHO_MAXIMO_MOTIVO,
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text=_("A pessoa lê este texto no aviso."),
    )
    grave = forms.BooleanField(
        label=_("Abuso grave, como ameaça ou falsa acusação de crime (pula os degraus)"),
        required=False,
    )
    sancao_grave = forms.ChoiceField(
        label=_("Sanção, se o abuso for grave"),
        choices=[("", _("Não é grave")), *((s.value, s.label) for s in SANCOES_DO_ABUSO_GRAVE)],
        required=False,
    )
    indicio_de_crime = forms.BooleanField(
        label=_("Há indício de crime (também comunicar às autoridades)"), required=False
    )

    def __init__(self, *args, com_conta: bool, **kwargs):
        super().__init__(*args, **kwargs)
        self.com_conta = com_conta
        if not com_conta:
            del self.fields["sancao_grave"]

    def clean(self):
        dados = super().clean()
        if self.com_conta and dados.get("grave") and dados.get("sancao_grave") not in Sancao.values:
            self.add_error("sancao_grave", _("Escolha a sanção do abuso grave."))
        return dados


class FormularioDeDecisao(forms.Form):
    decisao = forms.ChoiceField(
        label=_("Decisão"),
        choices=[("anular", _("Anular a sanção")), ("manter", _("Manter a sanção"))],
    )
    texto = forms.CharField(
        label=_("Resposta ao recurso"),
        max_length=TAMANHO_MAXIMO_RESPOSTA,
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text=_("Vai por email para a pessoa. Manter faz a sanção valer já."),
    )
