"""Formulários do módulo contas, com lista fechada de campos (ADR 0017)."""

from allauth.account.forms import SignupForm
from django import forms
from django.contrib.auth import get_user_model

from .models import Campus, Perfil, Turma, normalizar_matricula

Usuario = get_user_model()


class FormularioDeCadastro(SignupForm):
    """Cadastro de aluno e de professor (ADR 0017 e 0020).

    O perfil administrador não aparece: ele só nasce pelo comando
    `criar_administrador`. O aluno declara ter 12 anos ou mais; a data de
    nascimento não é coletada.
    """

    nome = forms.CharField(label="Nome completo", max_length=150)
    perfil = forms.ChoiceField(
        label="Você é",
        choices=[(Perfil.ALUNO, "Aluno"), (Perfil.PROFESSOR, "Professor")],
        widget=forms.RadioSelect,
    )
    matricula = forms.CharField(
        label="Matrícula (aluno) ou SIAPE (professor)",
        max_length=20,
    )
    declara_idade = forms.BooleanField(
        label="Tenho 12 anos ou mais",
        required=False,
        help_text="Obrigatório para alunos. Menores de 12 anos não podem ter conta.",
    )
    aceita_termos = forms.BooleanField(
        label="Li e aceito os termos de uso e a política de privacidade",
        help_text="Os termos estão no link “Termos e privacidade”, no rodapé da página.",
        required=True,
    )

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

    def clean_matricula(self) -> str:
        matricula = normalizar_matricula(self.cleaned_data["matricula"])
        if not matricula:
            raise forms.ValidationError("Informe a matrícula ou o SIAPE.")
        if Usuario.objects.filter(matricula=matricula).exists():
            raise forms.ValidationError("Já existe uma conta com esta matrícula.")
        return matricula

    def clean(self):
        dados = super().clean()
        if dados.get("perfil") == Perfil.ALUNO and not dados.get("declara_idade"):
            self.add_error(
                "declara_idade", "Para criar uma conta de aluno, é preciso ter 12 anos ou mais."
            )
        return dados


class FormularioDeTurma(forms.ModelForm):
    class Meta:
        model = Turma
        fields = ["nome", "campus"]

    def __init__(self, *args, campi=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["campus"].queryset = campi if campi is not None else Campus.objects.none()


class FormularioDeCodigo(forms.Form):
    codigo = forms.CharField(
        label="Código da turma",
        max_length=20,
        help_text="Peça o código ao professor da turma.",
        widget=forms.TextInput(attrs={"autocomplete": "off", "autocapitalize": "characters"}),
    )


class FormularioDeTrocaDeTurma(forms.Form):
    turma = forms.ModelChoiceField(label="Turma nova", queryset=Turma.objects.none())

    def __init__(self, *args, turmas=None, **kwargs):
        super().__init__(*args, **kwargs)
        if turmas is not None:
            self.fields["turma"].queryset = turmas


class FormularioDeExclusao(forms.Form):
    confirmo = forms.BooleanField(
        label="Entendo que a exclusão é imediata e não pode ser desfeita",
        required=True,
    )
