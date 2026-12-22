"""Grade de correção do ENEM: os níveis de cada competência e os motivos de nota zero (ADR 0054).

Os textos são cópia literal da cartilha "A redação do Enem 2026: cartilha do
participante" (Inep, seções "Como será atribuída a nota à redação?" e 1.1 a 1.5):
https://download.inep.gov.br/publicacoes/institucionais/avaliacoes_e_exames_da_educacao_basica/cartilha_enem_2026.pdf
Quando o Inep publicar uma cartilha nova, confira os textos um a um. Os rótulos curtos
dos motivos são do Escriba.
"""

from dataclasses import dataclass

from django.db import models
from django.utils.translation import gettext_lazy as _

# Um dicionário por competência, da 1 à 5: nota para a descrição do nível.
DESCRICOES = [
    {
        200: _(
            "Demonstra excelente domínio da modalidade escrita formal da língua portuguesa e de "
            "escolha de registro. Desvios gramaticais ou de convenções da escrita serão aceitos "
            "somente como excepcionalidade e quando não caracterizarem reincidência."
        ),
        160: _(
            "Demonstra bom domínio da modalidade escrita formal da língua portuguesa e de escolha "
            "de registro, com poucos desvios gramaticais e de convenções da escrita."
        ),
        120: _(
            "Demonstra domínio mediano da modalidade escrita formal da língua portuguesa e de "
            "escolha de registro, com alguns desvios gramaticais e de convenções da escrita."
        ),
        80: _(
            "Demonstra domínio insuficiente da modalidade escrita formal da língua portuguesa, "
            "com muitos desvios gramaticais, de escolha de registro e de convenções da escrita."
        ),
        40: _(
            "Demonstra domínio precário da modalidade escrita formal da língua portuguesa, de "
            "forma sistemática, com diversificados e frequentes desvios gramaticais, de escolha "
            "de registro e de convenções da escrita."
        ),
        0: _("Demonstra desconhecimento da modalidade escrita formal da língua portuguesa."),
    },
    {
        200: _(
            "Desenvolve o tema por meio de argumentação consistente, a partir de um repertório "
            "sociocultural produtivo, e apresenta excelente domínio do texto "
            "dissertativo-argumentativo."
        ),
        160: _(
            "Desenvolve o tema por meio de argumentação consistente e apresenta bom domínio do "
            "texto dissertativo-argumentativo, com proposição, argumentação e conclusão."
        ),
        120: _(
            "Desenvolve o tema por meio de argumentação previsível e apresenta domínio mediano do "
            "texto dissertativo-argumentativo, com proposição, argumentação e conclusão."
        ),
        80: _(
            "Desenvolve o tema recorrendo à cópia de trechos dos textos motivadores ou apresenta "
            "domínio insuficiente do texto dissertativo-argumentativo, não atendendo à estrutura "
            "com proposição, argumentação e conclusão."
        ),
        40: _(
            "Apresenta o assunto, tangenciando o tema, ou demonstra domínio precário do texto "
            "dissertativo-argumentativo, com traços constantes de outros tipos textuais."
        ),
        0: _(
            "Fuga ao tema/não atendimento à estrutura dissertativo-argumentativa. Nestes casos a "
            "redação recebe nota 0 (zero) e é anulada."
        ),
    },
    {
        200: _(
            "Apresenta informações, fatos e opiniões relacionados ao tema proposto, de forma "
            "consistente e organizada, configurando autoria, em defesa de um ponto de vista."
        ),
        160: _(
            "Apresenta informações, fatos e opiniões relacionados ao tema, de forma organizada, "
            "com indícios de autoria, em defesa de um ponto de vista."
        ),
        120: _(
            "Apresenta informações, fatos e opiniões relacionados ao tema, limitados aos "
            "argumentos dos textos motivadores e pouco organizados, em defesa de um ponto de vista."
        ),
        80: _(
            "Apresenta informações, fatos e opiniões relacionados ao tema, mas desorganizados ou "
            "contraditórios e limitados aos argumentos dos textos motivadores, em defesa de um "
            "ponto de vista."
        ),
        40: _(
            "Apresenta informações, fatos e opiniões pouco relacionados ao tema ou incoerentes e "
            "sem defesa de um ponto de vista."
        ),
        0: _(
            "Apresenta informações, fatos e opiniões não relacionados ao tema e sem defesa de um "
            "ponto de vista."
        ),
    },
    {
        200: _(
            "Articula bem as partes do texto e apresenta repertório diversificado de recursos "
            "coesivos."
        ),
        160: _(
            "Articula as partes do texto, com poucas inadequações, e apresenta repertório "
            "diversificado de recursos coesivos."
        ),
        120: _(
            "Articula as partes do texto, de forma mediana, com inadequações, e apresenta "
            "repertório pouco diversificado de recursos coesivos."
        ),
        80: _(
            "Articula as partes do texto, de forma insuficiente, com muitas inadequações, e "
            "apresenta repertório limitado de recursos coesivos."
        ),
        40: _("Articula as partes do texto de forma precária."),
        0: _("Não articula as informações."),
    },
    {
        200: _(
            "Elabora muito bem proposta de intervenção, detalhada, relacionada ao tema e "
            "articulada à discussão desenvolvida no texto."
        ),
        160: _(
            "Elabora bem proposta de intervenção relacionada ao tema e articulada à discussão "
            "desenvolvida no texto."
        ),
        120: _(
            "Elabora, de forma mediana, proposta de intervenção relacionada ao tema e articulada "
            "à discussão desenvolvida no texto."
        ),
        80: _(
            "Elabora, de forma insuficiente, proposta de intervenção relacionada ao tema, ou não "
            "articulada com a discussão desenvolvida no texto."
        ),
        40: _("Apresenta proposta de intervenção vaga, precária ou relacionada apenas ao assunto."),
        0: _(
            "Não apresenta proposta de intervenção ou apresenta proposta não relacionada ao tema "
            "ou ao assunto."
        ),
    },
]


class MotivoZero(models.TextChoices):
    """As razões da cartilha para a redação inteira receber zero."""

    FUGA_AO_TEMA = "fuga_ao_tema", _("Fuga ao tema")
    OUTRO_TIPO_TEXTUAL = "outro_tipo_textual", _("Outro tipo de texto")
    EM_BRANCO = "em_branco", _("Em branco")
    TEXTO_INSUFICIENTE = "texto_insuficiente", _("Texto insuficiente")
    ANULADA = "anulada", _("Anulada de propósito")
    PARTE_DESCONECTADA = "parte_desconectada", _("Parte desconectada do tema")
    IDENTIFICACAO = "identificacao", _("Identificação do autor")
    LINGUA_ESTRANGEIRA = "lingua_estrangeira", _("Língua estrangeira")
    ILEGIVEL = "ilegivel", _("Texto ilegível")


@dataclass(frozen=True)
class Motivo:
    codigo: str
    rotulo: str
    texto: str


_TEXTOS_DOS_MOTIVOS = {
    MotivoZero.FUGA_AO_TEMA: _("Fuga total ao tema."),
    MotivoZero.OUTRO_TIPO_TEXTUAL: _("Não obediência ao tipo dissertativo-argumentativo."),
    MotivoZero.EM_BRANCO: _(
        "Ausência de texto escrito na Folha de Redação, que será considerada “Em Branco”."
    ),
    MotivoZero.TEXTO_INSUFICIENTE: _(
        "Extensão de até 7 (sete) linhas manuscritas, qualquer que seja o conteúdo, ou extensão "
        "de até 10 (dez) linhas escritas no sistema Braille, situações que configurarão “Texto "
        "insuficiente”."
    ),
    MotivoZero.ANULADA: _(
        "Impropérios, desenhos e outras formas propositais de anulação, o que configurará "
        "“Anulada”."
    ),
    MotivoZero.PARTE_DESCONECTADA: _("Parte deliberadamente desconectada do tema proposto."),
    MotivoZero.IDENTIFICACAO: _(
        "Nome, assinatura, rubrica ou qualquer outra forma de identificação fora do espaço "
        "destinado exclusivamente para isso, em qualquer parte da Folha de Redação, o que "
        "configurará “Anulada”."
    ),
    MotivoZero.LINGUA_ESTRANGEIRA: _(
        "Texto escrito predominantemente ou integralmente em língua estrangeira."
    ),
    MotivoZero.ILEGIVEL: _(
        "Texto ilegível, que impossibilite sua leitura por dois(duas) avaliadores(as) "
        "independentes, o que configurará “Anulada”."
    ),
}

MOTIVOS = {
    motivo.value: Motivo(motivo.value, motivo.label, _TEXTOS_DOS_MOTIVOS[motivo])
    for motivo in MotivoZero
}
