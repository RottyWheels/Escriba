"""Argon2 ajustado para a instância de 2 GB (ADR 0017).

O padrão do Django usa 100 MiB por login; aqui são cerca de 19 MiB,
com time_cost 2 e parallelism 1 (parâmetros mínimos recomendados pela OWASP).
"""

from django.contrib.auth.hashers import Argon2PasswordHasher


class Argon2RedaWriteHasher(Argon2PasswordHasher):
    # Mesmo prefixo do hasher padrão: os parâmetros ficam gravados em cada hash.
    algorithm = "argon2"
    memory_cost = 19 * 1024  # KiB
    time_cost = 2
    parallelism = 1
