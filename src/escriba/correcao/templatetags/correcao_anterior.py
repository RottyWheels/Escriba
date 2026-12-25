"""A correção da versão anterior, ao lado da folha na reescrita (ADR 0051).

É uma tag porque a tela de escrita é do módulo `redacoes`, que fica abaixo de
`correcao` e não pode importá-lo.
"""

from django import template

from .. import servicos

register = template.Library()


@register.inclusion_tag("correcao/_correcao_anterior.html")
def correcao_anterior(user, redacao):
    return servicos.resumo_para_reescrita(user, redacao)
