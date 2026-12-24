"""Formulários do módulo correcao: só validam o formato; a regra fica em `servicos`."""

from django import forms
from django.utils.translation import gettext_lazy as _

from .grade import DESCRICOES, MotivoZero
from .models import (
    COMPETENCIAS,
    NOTAS_VALIDAS,
    TAMANHO_MAXIMO_COMENTARIO,
    TAMANHO_MAXIMO_COMENTARIO_MARCADOR,
    MarcadorTipo,
)

# Não há opção "sem nota": nenhum botão marcado quer dizer "ainda não avaliei" (ADR 0065).
ESCALA = [(nota, str(nota)) for nota in NOTAS_VALIDAS]
# O nome de cada nível, escrito embaixo da nota no botão (ADR 0035).
NIVEIS = dict(
    zip(
        NOTAS_VALIDAS,
        [_("Ausente"), _("Precário"), _("Insuficiente"), _("Mediano"), _("Bom"), _("Excelente")],
        strict=True,
    )
)
NOMES_DAS_COMPETENCIAS = [
    _("Competência 1: norma escrita"),
    _("Competência 2: compreensão da proposta"),
    _("Competência 3: seleção e organização dos argumentos"),
    _("Competência 4: coesão"),
    _("Competência 5: proposta de intervenção"),
]


def descricoes_em_ordem(descricoes: dict) -> list[dict]:
    """Os seis níveis de uma competência, do maior para o menor."""
    return [
        {"nota": nota, "nivel": NIVEIS[nota], "texto": descricoes[nota]}
        for nota in sorted(descricoes, reverse=True)
    ]


class FormularioDeMarcador(forms.Form):
    """Marca um trecho (texto) ou uma área (PDF).

    Com JavaScript, a seleção na folha preenche `inicio` e `fim` (ou o retângulo).
    Sem ele, o professor digita o trecho e qual ocorrência marcar, ou a área em
    porcentagem da página: os dois caminhos funcionam só com o teclado (RNF12).
    """

    tipo = forms.ModelChoiceField(
        label=_("Tipo"), queryset=MarcadorTipo.objects.all(), empty_label=None
    )
    comentario = forms.CharField(
        label=_("Comentário (opcional)"),
        required=False,
        max_length=TAMANHO_MAXIMO_COMENTARIO_MARCADOR,
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    # Texto
    inicio = forms.IntegerField(required=False, min_value=0, widget=forms.HiddenInput)
    fim = forms.IntegerField(required=False, min_value=1, widget=forms.HiddenInput)
    trecho = forms.CharField(
        label=_("Trecho"),
        required=False,
        max_length=500,
        help_text=_("Selecione o trecho na redação ou digite-o aqui, como está escrito."),
    )
    ocorrencia = forms.IntegerField(
        label=_("Ocorrência"),
        required=False,
        min_value=1,
        initial=1,
        help_text=_("Se o trecho aparece mais de uma vez: 1 para a primeira, 2 para a segunda…"),
    )
    # PDF, em porcentagem da página como é exibida (origem no canto superior esquerdo)
    pagina = forms.IntegerField(label=_("Página"), required=False, min_value=1)
    x = forms.DecimalField(label=_("Esquerda (%)"), required=False, min_value=0, max_value=100)
    y = forms.DecimalField(label=_("Topo (%)"), required=False, min_value=0, max_value=100)
    largura = forms.DecimalField(label=_("Largura (%)"), required=False, min_value=0, max_value=100)
    altura = forms.DecimalField(label=_("Altura (%)"), required=False, min_value=0, max_value=100)

    def trecho_em(self, texto: str) -> tuple[int, int]:
        """Posições do trecho: as da seleção ou a n-ésima ocorrência do que foi digitado."""
        dados = self.cleaned_data
        if dados.get("inicio") is not None and dados.get("fim") is not None:
            return dados["inicio"], dados["fim"]
        trecho = dados.get("trecho") or ""
        if not trecho.strip():
            raise forms.ValidationError(
                _("Selecione ou digite o trecho a marcar."), code="sem_trecho"
            )
        inicio = -1
        for _vez in range(dados.get("ocorrencia") or 1):
            inicio = texto.find(trecho, inicio + 1)
            if inicio < 0:
                raise forms.ValidationError(
                    _("Esse trecho não aparece na redação."), code="trecho_ausente"
                )
        return inicio, inicio + len(trecho)

    def area(self) -> dict:
        """Área em coordenadas entre 0 e 1."""
        dados = self.cleaned_data
        campos = ("x", "y", "largura", "altura")
        if dados.get("pagina") is None or any(dados.get(c) is None for c in campos):
            raise forms.ValidationError(
                _("Marque a área na página ou preencha os cinco campos."), code="area_incompleta"
            )
        return {"pagina": dados["pagina"], **{c: float(dados[c]) / 100 for c in campos}}


class FormularioDeNotas(forms.Form):
    """RF25: as cinco competências (vazias até o professor decidir) e o comentário geral."""

    motivo_zero = forms.ChoiceField(
        label=_("Nota zero na redação inteira"),
        choices=[("", _("Não se aplica")), *MotivoZero.choices],
        required=False,
        help_text=_("Ao escolher um motivo, as cinco competências ficam com 0."),
    )
    comentario = forms.CharField(
        label=_("Comentário geral"),
        required=False,
        max_length=TAMANHO_MAXIMO_COMENTARIO,
        widget=forms.Textarea(attrs={"rows": 5}),
    )

    def __init__(self, *args, **kwargs):
        # A tela de correção também tem o comentário do marcador: sem o prefixo, os dois
        # campos teriam o id `id_comentario`, e o rótulo "Comentário geral" apontaria para o
        # campo errado (WCAG 1.3.1 e 4.1.2).
        kwargs.setdefault("auto_id", "notas_%s")
        super().__init__(*args, **kwargs)
        for campo, rotulo in zip(COMPETENCIAS, NOMES_DAS_COMPETENCIAS, strict=True):
            self.fields[campo] = forms.TypedChoiceField(
                label=rotulo,
                choices=ESCALA,
                coerce=int,
                empty_value=None,
                required=False,
                widget=forms.RadioSelect,
            )
        self.order_fields(["motivo_zero", *COMPETENCIAS, "comentario"])

    def notas(self) -> dict:
        return {campo: self.cleaned_data.get(campo) for campo in COMPETENCIAS}

    def campos_de_nota(self):
        """Cada competência com as opções da escala, para a tela desenhar os botões."""
        grupos = []
        for nome, descricoes in zip(COMPETENCIAS, DESCRICOES, strict=True):
            campo = self[nome]
            atual = "" if campo.value() is None else str(campo.value())
            opcoes = [
                {
                    "valor": str(valor),
                    "rotulo": rotulo,
                    "nivel": NIVEIS[valor],
                    "texto": descricoes[valor],
                    "marcada": str(valor) == atual,
                }
                for valor, rotulo in ESCALA
            ]
            grupos.append(
                {
                    "campo": campo,
                    "opcoes": opcoes,
                    "descricoes": descricoes_em_ordem(descricoes),
                }
            )
        return grupos


class FormularioDeFiltroDeNotas(forms.Form):
    """Filtros do painel de notas (ADR 0044). Vai por GET, então a URL guarda o recorte.

    As opções de atividade e de turma vêm só do que o professor já vê; um id de fora
    delas é recusado como qualquer outra escolha inválida."""

    atividade = forms.ChoiceField(label=_("Atividade"), required=False)
    de = forms.DateField(
        label=_("Corrigidas a partir de"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    ate = forms.DateField(
        label=_("Corrigidas até"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def __init__(self, *args, atividades, turmas=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["atividade"].choices = [
            ("", _("Todas as atividades")),
            *[(str(id_), tema) for id_, tema in atividades],
        ]
        self.com_turmas = turmas is not None
        if self.com_turmas:
            self.fields["turmas"] = forms.MultipleChoiceField(
                label=_("Turmas"),
                required=False,
                choices=[(str(id_), nome) for id_, nome in turmas],
                widget=forms.CheckboxSelectMultiple,
            )
            self.fields["arquivadas"] = forms.BooleanField(
                label=_("Incluir turmas arquivadas"), required=False
            )
            self.order_fields(["turmas", "arquivadas", "atividade", "de", "ate"])

    def clean(self):
        dados = super().clean()
        if dados.get("de") and dados.get("ate") and dados["de"] > dados["ate"]:
            self.add_error("ate", _("A data final não pode ser anterior à inicial."))
        return dados
