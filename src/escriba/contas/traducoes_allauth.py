"""Frases do allauth que o catálogo dele traz pela metade em inglês (ADR 0025 e 0027).

Declarar o texto original aqui faz o `makemessages` levá-lo para o catálogo do projeto,
que vale sobre o do allauth. Este módulo não é importado por ninguém.
"""

from django.utils.translation import gettext_noop

gettext_noop("Already have an account? Then please %(link)ssign in%(end_link)s.")
