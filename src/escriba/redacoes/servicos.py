"""Interface pública do módulo redacoes.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.

O envio (RF15, RF16 e RF31) é validado aqui, com a linha da redação travada por
`select_for_update()`: prazo checado no servidor a cada envio (RN05 e RS01),
uma redação por aluno por atividade (RN06), hora do primeiro envio guardada
(RN07) e nenhum reenvio depois que a correção começa (RS02, reforçado pelo
gatilho da migração 0002).

PDFs (ADR 0017): conferidos e sanitizados em `pdf.py` antes da transação, que
é curta. O arquivo vai para fora da pasta pública com nome UUID. O PDF trocado
ou apagado sai do disco só depois do commit; se a gravação no banco falha, o
arquivo novo é apagado na hora.

Reescrita (ADR 0051): depois de corrigida, o aluno pode escrever uma versão nova.
Cada versão é uma linha, com a própria correção; a anterior não muda.

Resumo diário (ADR 0057): o professor recebe por email, uma vez por dia, quantas
redações novas chegaram. `resumo_em` marca as que já entraram num resumo.

Rascunho (ADR 0050): o texto ainda não enviado, salvo enquanto o aluno escreve.
Vale a mesma regra de quando se pode enviar; some no envio.
"""

import hashlib
import logging
import time
import unicodedata
import uuid
from contextlib import contextmanager
from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import IntegrityError, connection, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from escriba.atividades import servicos as atividades
from escriba.contas import servicos as contas
from escriba.contas.servicos import ErroDeRegra
from escriba.nucleo.servicos import (
    Expurgo,
    TipoAviso,
    TipoEvento,
    avisar,
    enviar_email,
    registrar_evento,
    registrar_expurgo,
)

from . import pdf, politicas
from .models import TAMANHO_MAXIMO_TEXTO, Formato, Rascunho, Redacao, Status

__all__ = [
    "MAXIMO_DE_PAGINAS",
    "TAMANHO_MAXIMO_PDF",
    "TAMANHO_MAXIMO_TEXTO",
    "VALIDADE_DO_RASCUNHO",
    "ErroDeRegra",
    "Status",
    "abrir_pdf",
    "apagar_redacoes_do_aluno",
    "atividades_com_rascunho",
    "concluir_correcao",
    "dados_do_usuario",
    "descartar_rascunho",
    "desenhar_areas",
    "e_professor_da_redacao",
    "enviar",
    "enviar_resumos_diarios",
    "estender_prazo",
    "expurgar_rascunhos",
    "iniciar_correcao",
    "pode_corrigir",
    "pode_reescrever",
    "pode_ver_redacoes_recebidas",
    "prazo_da_redacao",
    "prazo_encerrado",
    "rascunho_pendente",
    "rascunhos_do_usuario",
    "reabrir_correcao",
    "redacoes_visiveis_para",
    "reescrever",
    "registrar_acesso",
    "registrar_acesso_ao_pdf",
    "salvar_rascunho",
    "salvar_rascunho_da_reescrita",
    "versao_seguinte",
    "versoes",
]

logger = logging.getLogger(__name__)

# Trava do PostgreSQL que deixa um só processo de PDF rodar por vez (ADR 0066).
TRAVA_DO_PDF = 6606
ESPERA_PELO_PDF = 3  # segundos

TAMANHO_MAXIMO_PDF = pdf.TAMANHO_MAXIMO_PDF
MAXIMO_DE_PAGINAS = pdf.MAXIMO_DE_PAGINAS
PASTA_DOS_PDFS = "redacoes"
# Depois do prazo o rascunho não pode mais virar envio; fica este tempo e é apagado.
VALIDADE_DO_RASCUNHO = timedelta(days=30)
# Redação mais antiga que isto não entra no resumo diário: se o comando ficar parado,
# a volta não despeja meses de envios num email só.
JANELA_DO_RESUMO = timedelta(days=7)

e_professor_da_redacao = politicas.e_professor_da_redacao
pode_ver_redacoes_recebidas = politicas.pode_ver_redacoes_recebidas


def prazo_da_redacao(redacao: Redacao):
    """O prazo que vale para o autor desta redação (ADR 0058)."""
    return atividades.prazo_do_aluno(redacao.atividade, redacao.aluno_id)


def pode_corrigir(user, redacao: Redacao, agora=None) -> bool:
    return politicas.pode_corrigir(user, redacao, agora, prazo=prazo_da_redacao(redacao))


def prazo_encerrado(redacao: Redacao, agora) -> bool:
    return politicas.prazo_encerrado(redacao, agora, prazo=prazo_da_redacao(redacao))


def redacoes_visiveis_para(user):
    """Escopo das redações (ADR 0017), para o módulo correcao."""
    return Redacao.objects.visiveis_para(user)


def versoes(user, redacao: Redacao) -> list[Redacao]:
    """As versões da mesma redação que `user` vê, da primeira à última (ADR 0051)."""
    return list(
        Redacao.objects.visiveis_para(user)
        .filter(aluno_id=redacao.aluno_id, atividade_id=redacao.atividade_id)
        .order_by("versao")
    )


def versao_seguinte(redacao: Redacao) -> Redacao | None:
    return Redacao.objects.filter(
        aluno_id=redacao.aluno_id,
        atividade_id=redacao.atividade_id,
        versao=redacao.versao + 1,
    ).first()


def pode_reescrever(user, redacao: Redacao) -> bool:
    """`user` pode escrever (ou trocar) a versão que vem depois desta."""
    return politicas.pode_reescrever(user, redacao, versao_seguinte(redacao))


# -------------------------------------------------------------------- envio
def _quebras_e_nfc(texto: str) -> str:
    """Quebras de linha do navegador viram `\\n` e o texto fica em NFC."""
    return unicodedata.normalize("NFC", texto.replace("\r\n", "\n").replace("\r", "\n"))


def _normalizar_texto(texto: str) -> str:
    """A forma do texto enviado, sobre a qual os marcadores contam os caracteres
    (ADR 0018)."""
    texto = _quebras_e_nfc(texto).strip()
    if not texto:
        raise ErroDeRegra(_("Escreva a redação antes de enviar."), codigo="redacao_vazia")
    if len(texto) > TAMANHO_MAXIMO_TEXTO:
        raise ErroDeRegra(
            _("A redação passa de %(limite)s caracteres.") % {"limite": TAMANHO_MAXIMO_TEXTO},
            codigo="redacao_longa",
        )
    return texto


def _hash(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def _guardar_pdf(conteudo: bytes) -> str:
    nome = f"{PASTA_DOS_PDFS}/{uuid.uuid4().hex}.pdf"
    return default_storage.save(nome, ContentFile(conteudo))


def _apagar_depois_do_commit(nome: str | None) -> None:
    if nome:
        transaction.on_commit(lambda: default_storage.delete(nome))


@contextmanager
def _vez_do_pdf():
    """Um processo de PDF por vez em todo o sistema (ADR 0066), para sobrar worker para o
    resto do site. Espera um pouco; se continuar ocupado, pede para tentar de novo.

    A trava vale até o fim da transação, e não da sessão: assim também funciona atrás de
    um pooler que troca de conexão entre transações, como o do ambiente de teste."""
    fim = time.monotonic() + ESPERA_PELO_PDF
    with transaction.atomic(), connection.cursor() as cursor:
        while True:
            cursor.execute("SELECT pg_try_advisory_xact_lock(%s)", [TRAVA_DO_PDF])
            if cursor.fetchone()[0]:
                break
            if time.monotonic() >= fim:
                raise ErroDeRegra(
                    _("O sistema está processando outro PDF. Tente de novo em alguns segundos."),
                    codigo="pdf_ocupado",
                )
            time.sleep(0.2)
        yield


def _conteudo(texto: str | None, arquivo) -> dict:
    """Confere o envio (texto OU PDF) e devolve as colunas do conteúdo. O PDF é
    sanitizado aqui, fora da transação, e só a versão limpa é guardada."""
    if (texto is None) == (arquivo is None):
        raise ErroDeRegra(
            _("Envie a redação como texto ou como PDF, um dos dois."), codigo="formato_ambiguo"
        )
    if texto is not None:
        texto = _normalizar_texto(texto)
        return {
            "formato": Formato.TEXTO,
            "texto": texto,
            "pdf_nome": None,
            "pdf_tamanho": None,
            "pdf_paginas": None,
            "hash_conteudo": _hash(texto.encode()),
        }
    dados = pdf.ler_arquivo(arquivo)
    with _vez_do_pdf():
        limpo = pdf.sanitizar(dados)
    return {
        "formato": Formato.PDF,
        "texto": None,
        "pdf_nome": _guardar_pdf(limpo.conteudo),
        "pdf_tamanho": len(limpo.conteudo),
        "pdf_paginas": limpo.paginas,
        "hash_conteudo": _hash(limpo.conteudo),
    }


def _atividade_do_aluno(aluno, atividade_id: int):
    """A atividade, se ela for de uma turma em que o aluno está aprovado e já começou."""
    atividade = atividades.atividades_visiveis_para(aluno).filter(pk=atividade_id).first()
    if atividade is None:
        raise ErroDeRegra(
            _("Esta atividade não é da sua turma."), codigo="atividade_de_outra_turma"
        )
    return atividade


def enviar(aluno, atividade, *, texto: str | None = None, arquivo=None) -> Redacao:
    """Primeiro envio ou edição da redação (RF15, RF16 e RF31).

    Cada envio é texto OU PDF e substitui o anterior; o PDF antigo sai do disco
    depois do commit. A turma é gravada no primeiro envio e não muda depois (com o aluno
    em mais de uma turma da atividade, a regra é a do ADR 0049).
    """
    if not politicas.pode_enviar_redacoes(aluno):
        raise ErroDeRegra(_("Só aluno aprovado numa turma envia redações."), codigo="sem_permissao")
    conteudo = _conteudo(texto, arquivo)
    try:
        with transaction.atomic():
            redacao = _gravar(aluno, atividade.pk, conteudo)
            _rascunhos(aluno, atividade.pk).delete()
            return redacao
    except BaseException:
        if conteudo["pdf_nome"]:
            default_storage.delete(conteudo["pdf_nome"])
        raise


def _gravar(aluno, atividade_id: int, conteudo: dict) -> Redacao:
    atividade = _atividade_do_aluno(aluno, atividade_id)
    agora = timezone.now()
    prazo = atividades.prazo_do_aluno(atividade, aluno.pk)
    if not politicas.atividade_aberta(atividade, agora, prazo=prazo):
        raise ErroDeRegra(
            _(
                "O prazo desta atividade terminou e a redação não foi enviada. Se precisar de "
                "mais tempo, fale com o professor."
            ),
            codigo="prazo_encerrado",
        )
    redacao = _travar(aluno, atividade_id)
    if redacao is None:
        try:
            with transaction.atomic():
                nova = Redacao.objects.create(
                    aluno=aluno,
                    atividade_id=atividade_id,
                    turma_id=contas.turma_do_envio_id(
                        aluno, atividade.turmas.values_list("pk", flat=True)
                    ),
                    primeiro_envio_em=agora,
                    enviado_em=agora,
                    **conteudo,
                )
                _avisar_redacao_nova(nova, atividade)
                return nova
        except IntegrityError:
            # Outro envio do mesmo aluno criou a linha primeiro: vira edição.
            redacao = _travar(aluno, atividade_id)
    if not redacao.aguardando:
        raise ErroDeRegra(
            _("A correção desta redação já começou. Ela não pode mais ser alterada."),
            codigo="correcao_iniciada",
        )
    return _substituir(redacao, conteudo, agora)


def _substituir(redacao: Redacao, conteudo: dict, agora) -> Redacao:
    pdf_antigo = redacao.pdf_nome
    for campo, valor in conteudo.items():
        setattr(redacao, campo, valor)
    redacao.enviado_em = agora
    redacao.save()
    if pdf_antigo != redacao.pdf_nome:
        _apagar_depois_do_commit(pdf_antigo)
    return redacao


def _avisar_redacao_nova(redacao: Redacao, atividade) -> None:
    """Avisa o professor da turma do primeiro envio (ADR 0047). Sem o nome do aluno."""
    professor_id = contas.professor_da_turma_id(redacao.turma_id)
    if professor_id is None:
        return
    mensagem = (
        _("Reescrita nova na atividade “%(tema)s”.")
        if redacao.reescrita
        else _("Redação nova na atividade “%(tema)s”.")
    )
    avisar(
        [professor_id],
        TipoAviso.REDACAO_ENVIADA,
        mensagem % {"tema": atividade.tema[:100]},
        url=reverse("redacoes:detalhe", args=[redacao.pk]),
    )


def _travar(aluno, atividade_id: int, versao: int = 1) -> Redacao | None:
    return (
        Redacao.objects.select_for_update()
        .filter(aluno=aluno, atividade_id=atividade_id, versao=versao)
        .first()
    )


# ------------------------------------------------------------ resumo diário
def enviar_resumos_diarios(*, simular: bool = False) -> tuple[int, int]:
    """Manda a cada professor um email com as redações que chegaram e ainda não
    apareceram num resumo (ADR 0057): só as que aguardam correção, dos últimos 7 dias,
    contadas por turma e atividade, sem nome de aluno. Quem não tem redação nova não
    recebe nada. Se um envio falha, as redações dele voltam na próxima execução.

    Devolve quantos emails foram (ou seriam) enviados e quantos falharam.
    """
    agora = timezone.now()
    novas = list(
        Redacao.objects.filter(
            resumo_em__isnull=True,
            status=Status.AGUARDANDO,
            primeiro_envio_em__gt=agora - JANELA_DO_RESUMO,
        ).select_related("atividade")
    )
    por_professor: dict[int, list[dict]] = {}
    for turma in contas.turmas_com_professor({redacao.turma_id for redacao in novas}):
        por_professor.setdefault(turma["professor_id"], []).append(turma)

    enviados = falhas = 0
    for professor_id, turmas in por_professor.items():
        nomes = {turma["turma_id"]: turma["turma"] for turma in turmas}
        do_professor = [redacao for redacao in novas if redacao.turma_id in nomes]
        if not simular:
            try:
                _enviar_resumo(turmas[0], nomes, do_professor, agora)
            except Exception:
                logger.exception("Falha no resumo diário do professor %s", professor_id)
                falhas += 1
                continue
            Redacao.objects.filter(pk__in=[r.pk for r in do_professor]).update(resumo_em=agora)
        enviados += 1
    return enviados, falhas


def _enviar_resumo(professor: dict, nomes: dict, redacoes: list[Redacao], agora) -> None:
    grupos: dict[tuple, dict] = {}
    for redacao in redacoes:
        grupo = grupos.setdefault(
            (redacao.atividade.prazo_em, redacao.atividade_id, redacao.turma_id),
            {
                "tema": redacao.atividade.tema,
                "turma": nomes[redacao.turma_id],
                "prazo_em": redacao.atividade.prazo_em,
                "encerrada": redacao.atividade.prazo_em <= agora,
                "envios": 0,
                "reescritas": 0,
            },
        )
        grupo["reescritas" if redacao.reescrita else "envios"] += 1
    total = len(redacoes)
    frase = ngettext(
        "%(total)s redação nova aguarda correção.",
        "%(total)s redações novas aguardam correção.",
        total,
    ) % {"total": total}
    assunto = ngettext(
        "[Escriba] %(total)s redação nova", "[Escriba] %(total)s redações novas", total
    ) % {"total": total}
    enviar_email(
        "resumo_diario",
        professor["email"],
        assunto,
        {
            "nome": professor["nome"],
            "frase": frase,
            "grupos": [grupos[chave] for chave in sorted(grupos)],
            "url_redacoes": f"{settings.SITE_URL}{reverse('redacoes:lista')}",
        },
    )


# ---------------------------------------------------------------- reescrita
def _travar_para_reescrever(aluno, redacao_id: int) -> tuple[Redacao, Redacao | None]:
    """A versão corrigida e a seguinte, se já houver, com as linhas travadas. Travar a
    primeira põe em fila dois envios simultâneos."""
    base = Redacao.objects.select_for_update().filter(pk=redacao_id, aluno=aluno).first()
    seguinte = base and _travar(aluno, base.atividade_id, base.versao + 1)
    if base is None or not politicas.pode_reescrever(aluno, base, seguinte):
        raise ErroDeRegra(
            _(
                "Não dá para reescrever esta redação agora. Atualize a página para ver a situação"
                " dela."
            ),
            codigo="reescrita_indisponivel",
        )
    return base, seguinte


def reescrever(aluno, redacao: Redacao, *, texto: str | None = None, arquivo=None) -> Redacao:
    """Envia a versão que vem depois de `redacao`, já corrigida, ou troca a que ainda
    aguarda correção (ADR 0051). Não tem prazo. A versão anterior e a correção dela
    não mudam."""
    if not politicas.pode_enviar_redacoes(aluno):
        raise ErroDeRegra(_("Só aluno aprovado numa turma envia redações."), codigo="sem_permissao")
    conteudo = _conteudo(texto, arquivo)
    try:
        with transaction.atomic():
            base, seguinte = _travar_para_reescrever(aluno, redacao.pk)
            if conteudo["hash_conteudo"] == base.hash_conteudo:
                raise ErroDeRegra(
                    _("A reescrita está igual à versão anterior."), codigo="reescrita_igual"
                )
            agora = timezone.now()
            if seguinte is None:
                seguinte = Redacao.objects.create(
                    aluno=aluno,
                    atividade_id=base.atividade_id,
                    turma_id=base.turma_id,
                    versao=base.versao + 1,
                    primeiro_envio_em=agora,
                    enviado_em=agora,
                    **conteudo,
                )
                _avisar_redacao_nova(seguinte, base.atividade)
            else:
                _substituir(seguinte, conteudo, agora)
            _rascunhos(aluno, base.atividade_id).delete()
            return seguinte
    except BaseException:
        if conteudo["pdf_nome"]:
            default_storage.delete(conteudo["pdf_nome"])
        raise


# ----------------------------------------------------------------- rascunho
def _rascunhos(aluno, atividade_id: int):
    """`aluno` pode ser o usuário ou o id dele."""
    return Rascunho.objects.filter(aluno=aluno, atividade_id=atividade_id)


@transaction.atomic
def salvar_rascunho(aluno, atividade, texto: str) -> Rascunho | None:
    """Guarda o que o aluno está escrevendo (ADR 0050). Não muda a redação enviada.

    Texto em branco, ou igual ao já enviado, apaga o rascunho e devolve `None`: não há
    nada pendente. O espaço do começo e do fim é mantido, para a escrita continuar de
    onde parou.
    """
    if not politicas.pode_enviar_redacoes(aluno):
        raise ErroDeRegra(_("Só aluno aprovado numa turma envia redações."), codigo="sem_permissao")
    atividade = _atividade_do_aluno(aluno, atividade.pk)
    prazo = atividades.prazo_do_aluno(atividade, aluno.pk)
    if not politicas.atividade_aberta(atividade, timezone.now(), prazo=prazo):
        raise ErroDeRegra(
            _("O prazo desta atividade terminou. O rascunho não foi salvo."),
            codigo="prazo_encerrado",
        )
    redacao = _travar(aluno, atividade.pk)
    if redacao is not None and not redacao.aguardando:
        raise ErroDeRegra(
            _("A correção desta redação já começou. Ela não pode mais ser alterada."),
            codigo="correcao_iniciada",
        )
    return _guardar_rascunho(aluno, atividade.pk, texto, redacao)


@transaction.atomic
def salvar_rascunho_da_reescrita(aluno, redacao: Redacao, texto: str) -> Rascunho | None:
    """O rascunho da versão que vem depois de `redacao` (ADR 0051)."""
    base, seguinte = _travar_para_reescrever(aluno, redacao.pk)
    return _guardar_rascunho(aluno, base.atividade_id, texto, seguinte or base)


def _guardar_rascunho(aluno, atividade_id: int, texto: str, enviada: Redacao | None):
    texto = _quebras_e_nfc(texto)
    if len(texto) > TAMANHO_MAXIMO_TEXTO:
        raise ErroDeRegra(
            _("A redação passa de %(limite)s caracteres.") % {"limite": TAMANHO_MAXIMO_TEXTO},
            codigo="redacao_longa",
        )
    if not texto.strip() or (enviada is not None and texto.strip() == enviada.texto):
        _rascunhos(aluno, atividade_id).delete()
        return None
    rascunho, _criado = Rascunho.objects.update_or_create(
        aluno=aluno,
        atividade_id=atividade_id,
        defaults={"texto": texto, "salvo_em": timezone.now()},
    )
    return rascunho


def rascunho_pendente(aluno, atividade, redacao: Redacao | None) -> Rascunho | None:
    """O rascunho que ainda difere do envio. Um salvamento que se cruze com o envio pode
    deixar uma cópia do texto enviado: ela não conta como pendente."""
    rascunho = _rascunhos(aluno, atividade.pk).first()
    if rascunho is None or (redacao is not None and rascunho.texto.strip() == redacao.texto):
        return None
    return rascunho


def atividades_com_rascunho(aluno) -> set[int]:
    return set(Rascunho.objects.filter(aluno=aluno).values_list("atividade_id", flat=True))


def descartar_rascunho(aluno, atividade) -> None:
    _rascunhos(aluno, atividade.pk).delete()


def expurgar_rascunhos(*, simular: bool = False) -> int:
    """Apaga os rascunhos de atividades encerradas há mais de `VALIDADE_DO_RASCUNHO` e
    parados há esse tempo: o de uma reescrita é salvo depois do prazo (ADR 0051)."""
    limite = timezone.now() - VALIDADE_DO_RASCUNHO
    vencidos = Rascunho.objects.filter(atividade__prazo_em__lt=limite, salvo_em__lt=limite)
    # O prazo estendido para o aluno também segura o rascunho dele (ADR 0058).
    estendidos = atividades.prazos_estendidos_depois_de(limite)
    for aluno_id, atividade_id in estendidos:
        vencidos = vencidos.exclude(aluno_id=aluno_id, atividade_id=atividade_id)
    if simular:
        return vencidos.count()
    quantidade = vencidos.delete()[0]
    registrar_expurgo(Expurgo.RASCUNHOS)
    return quantidade


# ------------------------------------------------- prazo por aluno (ADR 0058)
@transaction.atomic
def estender_prazo(professor, atividade, aluno_id: int, prazo_em) -> None:
    """Estende o prazo de um aluno, se a correção da redação dele não começou: depois
    disso o texto está congelado (RS02) e o prazo novo não serviria."""
    redacoes = Redacao.objects.select_for_update().filter(
        aluno_id=aluno_id, atividade_id=atividade.pk
    )
    if any(not redacao.aguardando for redacao in redacoes):
        raise ErroDeRegra(
            _("A correção da redação deste aluno já começou. O prazo não pode mais mudar."),
            codigo="correcao_iniciada",
        )
    atividades.estender_prazo(professor, atividade, aluno_id, prazo_em)


# ------------------------------------------------------- status da correção
# Chamados pelo módulo correcao. A redação é travada, e a transição só acontece a
# partir do status esperado (ADR 0018); o gatilho garante que o conteúdo não muda
# fora de "aguardando".
def _mudar_status(redacao: Redacao, de: str, para: str) -> Redacao:
    atual = Redacao.objects.select_for_update().get(pk=redacao.pk)
    if atual.status != de:
        raise ErroDeRegra(
            _("Esta redação mudou desde que você abriu a página. Atualize e tente de novo."),
            codigo="status_inesperado",
        )
    atual.status = para
    atual.save(update_fields=["status"])
    return atual


@transaction.atomic
def iniciar_correcao(redacao: Redacao) -> Redacao:
    """Aguardando → em correção: a primeira marcação ou nota congela o texto (RS02).
    Nos outros status, só devolve a redação travada e atualizada."""
    atual = Redacao.objects.select_for_update().get(pk=redacao.pk)
    if atual.status != Status.AGUARDANDO:
        return atual
    # O rascunho de edição desta versão já não pode ser enviado; se ficasse, apareceria
    # como começo de uma reescrita (ADR 0051).
    _rascunhos(atual.aluno_id, atual.atividade_id).delete()
    return _mudar_status(atual, Status.AGUARDANDO, Status.EM_CORRECAO)


@transaction.atomic
def concluir_correcao(redacao: Redacao) -> Redacao:
    """Em correção → concluída: o aluno passa a ver o resultado (RN14 e RF29)."""
    return _mudar_status(redacao, Status.EM_CORRECAO, Status.CONCLUIDA)


@transaction.atomic
def reabrir_correcao(redacao: Redacao) -> Redacao:
    """Concluída → em correção: o professor volta para ajustar (RF26)."""
    return _mudar_status(redacao, Status.CONCLUIDA, Status.EM_CORRECAO)


# ---------------------------------------------------------------- acesso
def abrir_pdf(redacao: Redacao):
    """Arquivo do PDF, para a view autenticada servir (ADR 0017)."""
    return default_storage.open(redacao.pdf_nome, "rb")


def desenhar_areas(redacao: Redacao, areas: list[dict]) -> bytes:
    """PDF da redação com as áreas desenhadas por cima (RF33), no processo isolado."""
    with abrir_pdf(redacao) as arquivo:
        dados = arquivo.read()
    if not areas:
        return dados  # nada a desenhar: o PDF guardado já é o sanitizado
    with _vez_do_pdf():
        return pdf.desenhar(dados, areas)


JANELA_DO_DOWNLOAD = timedelta(minutes=5)


def registrar_acesso(user, redacao: Redacao) -> None:
    """ADR 0007 e 0020: o professor abrir a redação de um aluno fica na trilha."""
    if politicas.e_professor_da_redacao(user, redacao):
        registrar_evento(TipoEvento.REDACAO_ACESSADA, ator=user, alvo=redacao)


def registrar_acesso_ao_pdf(user, redacao: Redacao) -> None:
    """ADR 0017: o download do PDF fica na trilha, de quem quer que seja. Downloads
    repetidos da mesma pessoa em poucos minutos contam uma vez (ADR 0069)."""
    registrar_evento(
        TipoEvento.REDACAO_PDF_ACESSADO, ator=user, alvo=redacao, janela=JANELA_DO_DOWNLOAD
    )


# ------------------------------------------------- acesso aos dados (LGPD)
def dados_do_usuario(usuario_id: int) -> tuple[dict[int, dict], dict[str, str]]:
    """As redações que a pessoa enviou, por id (para juntar as correções), e os PDFs:
    nome dentro do pacote -> nome no armazenamento."""
    redacoes, arquivos = {}, {}
    consulta = Redacao.objects.filter(aluno_id=usuario_id).select_related("atividade")
    for redacao in consulta.order_by("primeiro_envio_em", "id"):
        item = {
            "tema": redacao.atividade.tema,
            "versao": redacao.versao,
            "formato": redacao.formato,
            "status": redacao.status,
            "primeiro_envio_em": redacao.primeiro_envio_em.isoformat(),
            "enviado_em": redacao.enviado_em.isoformat(),
        }
        if redacao.pdf_nome:
            item["pdf"] = f"redacoes/redacao-{redacao.pk}.pdf"
            arquivos[item["pdf"]] = redacao.pdf_nome
        else:
            item["texto"] = redacao.texto
        redacoes[redacao.pk] = item
    return redacoes, arquivos


def rascunhos_do_usuario(usuario_id: int) -> list[dict]:
    """Os textos ainda não enviados: também são dados da pessoa (ADR 0050)."""
    consulta = Rascunho.objects.filter(aluno_id=usuario_id).select_related("atividade")
    return [
        {
            "tema": rascunho.atividade.tema,
            "texto": rascunho.texto,
            "salvo_em": rascunho.salvo_em.isoformat(),
        }
        for rascunho in consulta.order_by("salvo_em", "id")
    ]


# --------------------------------------------------- exclusão de conta (LGPD)
def apagar_redacoes_do_aluno(usuario_id: int) -> None:
    """Gancho de exclusão (ADR 0018): apaga as redações do aluno, e os PDFs depois do
    commit. A correção e os marcadores caem em cascata. Os rascunhos vão junto."""
    Rascunho.objects.filter(aluno_id=usuario_id).delete()
    redacoes = Redacao.objects.filter(aluno_id=usuario_id)
    for nome in redacoes.exclude(pdf_nome=None).values_list("pdf_nome", flat=True):
        _apagar_depois_do_commit(nome)
    redacoes.delete()
