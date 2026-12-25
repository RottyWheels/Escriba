"""Formulários do módulo contas, com lista fechada de campos (ADR 0017)."""

from allauth.account.forms import SignupForm
from django import forms
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from escriba.nucleo.servicos import TipoEvento

from . import servicos
from .models import Campus, Perfil, Turma, nome_invalido, normalizar_matricula
from .trilha import TIPOS_DE_ALVO

Usuario = get_user_model()


def _link_em_outra_aba(rota, texto):
    return format_html('<a href="{}" target="_blank" rel="noopener">{}</a>', reverse(rota), texto)


class FormularioDeCadastro(SignupForm):
    """Cadastro de aluno e de professor (ADR 0017 e 0020).

    O perfil administrador não aparece: ele só nasce pelo comando
    `criar_administrador`. O aluno declara ter 12 anos ou mais; a data de
    nascimento não é coletada.
    """

    nome = forms.CharField(label=_("Nome completo"), max_length=150)
    perfil = forms.ChoiceField(
        label=_("Você é"),
        choices=[(Perfil.ALUNO, _("Aluno")), (Perfil.PROFESSOR, _("Professor"))],
        widget=forms.RadioSelect,
    )
    matricula = forms.CharField(
        label=_("Matrícula (aluno) ou SIAPE (professor)"),
        max_length=20,
    )
    declara_idade = forms.BooleanField(
        label=_("Tenho 12 anos ou mais"),
        required=False,
        help_text=_("Obrigatório para alunos. Menores de 12 anos não podem ter conta."),
    )
    aceita_termos = forms.BooleanField(
        label=_("Li e aceito os termos de uso e a política de privacidade"),
        required=True,
    )

    ROTULOS_DA_MATRICULA = {Perfil.ALUNO: _("Matrícula"), Perfil.PROFESSOR: _("SIAPE")}

    field_order = [
        "nome",
        "email",
        "perfil",
        "matricula",
        "password1",
        "password2",
        "declara_idade",
        "aceita_termos",
    ]

    def __init__(self, *args, **kwargs):
        # Rótulos sem os dois-pontos do Django e campos sem o placeholder do allauth, que
        # só repetia o rótulo.
        kwargs.setdefault("label_suffix", "")
        self.matricula_em_uso = False
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs.pop("placeholder", None)
        self.fields["password1"].help_text = _(
            "Mínimo de 12 caracteres. Não use só números, uma senha comum ou algo parecido "
            "com o seu nome ou email."
        )
        # Abrem em outra aba para não perder o que já foi digitado.
        self.fields["aceita_termos"].help_text = format_html(
            _("Leia os {termos} e a {privacidade} (abrem em outra aba)."),
            termos=_link_em_outra_aba("contas:termos", _("termos de uso")),
            privacidade=_link_em_outra_aba("contas:privacidade", _("política de privacidade")),
        )
        # O perfil é escolhido antes do formulário (RF01). Sem um perfil válido, o campo
        # continua visível, com a escolha.
        perfil = self.data.get("perfil") or self.initial.get("perfil")
        if perfil not in self.ROTULOS_DA_MATRICULA:
            return
        self.fields["perfil"].widget = forms.HiddenInput()
        self.fields["matricula"].label = self.ROTULOS_DA_MATRICULA[perfil]
        if perfil == Perfil.PROFESSOR:
            del self.fields["declara_idade"]

    def clean_nome(self) -> str:
        nome = self.cleaned_data["nome"]
        if nome_invalido(nome):
            raise forms.ValidationError(
                _("O nome não pode começar com =, +, - ou @ nem ter caracteres de controle."),
                code="nome_invalido",
            )
        return nome

    def clean_email(self) -> str:
        servicos.liberar_cadastro_vencido(email=self.cleaned_data["email"])
        return super().clean_email()

    def clean_matricula(self) -> str:
        matricula = normalizar_matricula(self.cleaned_data["matricula"])
        if not matricula:
            raise forms.ValidationError(_("Informe a matrícula ou o SIAPE."), code="sem_matricula")
        if "@" in matricula:
            # Um email aqui confundiria a busca do atendimento (ADR 0069).
            raise forms.ValidationError(
                _("A matrícula ou o SIAPE não pode ter @."), code="matricula_invalida"
            )
        servicos.liberar_cadastro_vencido(matricula=matricula)
        # Não vira erro do formulário: a conta nasce sem matrícula e não se confirma,
        # para a tela não revelar quem tem conta (ADR 0068).
        self.matricula_em_uso = Usuario.objects.filter(matricula=matricula).exists()
        return matricula

    def clean(self):
        dados = super().clean()
        if dados.get("perfil") == Perfil.ALUNO and not dados.get("declara_idade"):
            self.add_error(
                "declara_idade",
                forms.ValidationError(
                    _("Para criar uma conta de aluno, é preciso ter 12 anos ou mais."),
                    code="menor_de_12_anos",
                ),
            )
        return dados


class FormularioDeTurma(forms.ModelForm):
    class Meta:
        model = Turma
        fields = ["nome", "campus"]

    def __init__(self, *args, campi=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["campus"].queryset = campi if campi is not None else Campus.objects.none()


class FormularioDeCampus(forms.ModelForm):
    class Meta:
        model = Campus
        fields = ["nome"]

    def clean_nome(self):
        nome = " ".join(self.cleaned_data["nome"].split())
        existente = Campus.objects.filter(nome__iexact=nome).exclude(pk=self.instance.pk)
        if existente.exists():
            raise forms.ValidationError(
                _("Já existe um campus com este nome."), code="campus_repetido"
            )
        return nome


class FormularioDeFiltroDeTurmas(forms.Form):
    """Filtros da lista de turmas do administrador (ADR 0048)."""

    ATIVAS, ARQUIVADAS, TODAS = "ativas", "arquivadas", "todas"

    campus = forms.ModelChoiceField(
        label=_("Campus"), required=False, empty_label=_("Todos"), queryset=Campus.objects.none()
    )
    situacao = forms.ChoiceField(
        label=_("Situação"),
        required=False,
        choices=[(ATIVAS, _("Ativas")), (ARQUIVADAS, _("Arquivadas")), (TODAS, _("Todas"))],
    )

    def __init__(self, *args, campi=None, **kwargs):
        super().__init__(*args, **kwargs)
        if campi is not None:
            self.fields["campus"].queryset = campi


class FormularioDeAuditoria(forms.Form):
    """Filtros da trilha de auditoria; todos opcionais (ADR 0048)."""

    tipo = forms.ChoiceField(
        label=_("Evento"), required=False, choices=[("", _("Todos")), *TipoEvento.choices]
    )
    de = forms.DateField(
        label=_("De"), required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    ate = forms.DateField(
        label=_("Até"), required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    ator = forms.CharField(
        label=_("Quem fez"),
        required=False,
        max_length=254,
        help_text=_("Nome, email, matrícula ou #número da conta."),
    )
    alvo_tipo = forms.ChoiceField(
        label=_("Tipo de alvo"), required=False, choices=[("", _("Todos")), *TIPOS_DE_ALVO]
    )
    alvo = forms.CharField(
        label=_("Alvo"),
        required=False,
        max_length=254,
        help_text=_("Conta, nome de campus ou de turma (escolha o tipo) ou #número."),
    )


class FormularioDeCodigo(forms.Form):
    codigo = forms.CharField(
        label=_("Código da turma"),
        max_length=20,
        help_text=_("Peça o código ao professor da turma."),
        widget=forms.TextInput(attrs={"autocomplete": "off", "autocapitalize": "characters"}),
    )


class FormularioDeInclusaoEmTurma(forms.Form):
    turma = forms.ModelChoiceField(
        label=_("Turma"), empty_label=_("Escolha a turma"), queryset=Turma.objects.none()
    )

    def __init__(self, *args, turmas=None, **kwargs):
        super().__init__(*args, **kwargs)
        if turmas is not None:
            self.fields["turma"].queryset = turmas


class FormularioDeExclusao(forms.Form):
    confirmo = forms.BooleanField(
        label=_("Entendo que a exclusão é imediata e não pode ser desfeita"),
        required=True,
    )
