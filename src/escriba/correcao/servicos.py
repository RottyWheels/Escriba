"""Interface pública do módulo correcao.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.

Só o professor da turma grava (RS04), e cada operação confere de novo a
permissão com a linha travada. A primeira marcação ou nota tira a redação de
"aguardando" e congela o texto (RS02 e ADR 0023); concluir mostra o resultado
ao aluno (RN14); reabrir devolve a correção ao rascunho para ajustes (RF26).
Mudança de nota vai para a auditoria sem os valores (ADR 0007 e 0018).
"""

import logging
import math
import uuid

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from escriba.contas.servicos import ErroDeRegra
from escriba.nucleo.servicos import (
    TipoAviso,
    TipoEvento,
    avisar,
    enviar_email,
    registrar_evento,
)
from escriba.redacoes import servicos as redacoes

from . import marcacao, politicas
from .grade import MOTIVOS, MotivoZero
from .models import (
    COMPETENCIAS,
    NOTAS_VALIDAS,
    TAMANHO_MAXIMO_COMENTARIO,
    TAMANHO_MAXIMO_COMENTARIO_MARCADOR,
    Correcao,
    Marcador,
    MarcadorTipo,
)

__all__ = [
    "COMPETENCIAS",
    "NOTAS_VALIDAS",
    "ErroDeRegra",
    "concluir",
    "conteudo_para_denuncia",
    "excluir_marcador",
    "marcar_area",
    "marcar_trecho",
    "pdf_marcado",
    "reabrir",
    "resumo_para_reescrita",
    "salvar_notas",
    "tipos_de_marcador",
]

logger = logging.getLogger(__name__)

TIPO_REPETICAO = "repeticao"
# Cada marcador pesa nas telas de correção e de resultado (ADR 0066).
MAXIMO_DE_MARCADORES = 500
# Arredondamento do navegador (porcentagem com duas casas): até isto além da borda, a
# área é encolhida para caber, em vez de recusada.
FOLGA = 1e-6


# ------------------------------------------------------------------ correção
def _correcao_para_editar(professor, redacao, versao_lida: str | None = None) -> Correcao:
    """Trava (ou cria) a correção da redação e passa a redação para "em correção"."""
    if politicas.aguarda_o_prazo(professor, redacao):
        raise ErroDeRegra(politicas.mensagem_do_prazo(redacao), codigo="prazo_em_aberto")
    if not politicas.pode_corrigir(professor, redacao):
        raise ErroDeRegra(
            _("Só o professor da turma corrige esta redação."), codigo="sem_permissao"
        )
    redacao = redacoes.iniciar_correcao(redacao)
    # Só depois da trava: daqui em diante o aluno não troca mais o envio (ADR 0069). As
    # telas sempre mandam o hash; sem ele ficam os comandos do servidor.
    if versao_lida is not None and versao_lida != redacao.hash_conteudo:
        raise ErroDeRegra(
            _(
                "O aluno trocou o envio depois que você abriu a redação. Confira o conteúdo "
                "desta página e repita."
            ),
            codigo="envio_trocado",
        )
    if not politicas.pode_editar(professor, redacao):
        raise ErroDeRegra(
            _("A correção está concluída. Reabra para ajustar."), codigo="correcao_concluida"
        )
    correcao, _criada = Correcao.objects.select_for_update().get_or_create(
        redacao=redacao, defaults={"professor": professor}
    )
    return correcao


def _comentario(texto: str, limite: int) -> str:
    texto = texto.replace("\r\n", "\n").strip()
    if len(texto) > limite:
        raise ErroDeRegra(
            _("O comentário passa de %(limite)s caracteres.") % {"limite": limite},
            codigo="comentario_longo",
        )
    return texto


def _caber(inicio: float, tamanho: float) -> float:
    """Encolhe o tamanho até `inicio <= 1 - tamanho` valer em ponto flutuante, que é a
    conta do CHECK do banco."""
    tamanho = min(tamanho, 1 - inicio)
    while inicio > 1 - tamanho:
        tamanho = math.nextafter(tamanho, 0)
    return tamanho


# ---------------------------------------------------------------- marcadores
def _checar_quantidade(correcao: Correcao, novos: int) -> None:
    if correcao.marcadores.count() + novos > MAXIMO_DE_MARCADORES:
        raise ErroDeRegra(
            _(
                "Uma correção aceita até %(limite)s marcadores, contando cada ocorrência de uma "
                "repetição. Apague algum ou escolha um trecho que se repete menos."
            )
            % {"limite": MAXIMO_DE_MARCADORES},
            codigo="marcadores_demais",
        )


def tipos_de_marcador() -> dict[str, MarcadorTipo]:
    """Os tipos de marcador por código, para quem marca de fora do módulo."""
    return {tipo.codigo: tipo for tipo in MarcadorTipo.objects.all()}


@transaction.atomic
def marcar_trecho(
    professor,
    redacao,
    *,
    tipo: MarcadorTipo,
    inicio: int,
    fim: int,
    comentario: str = "",
    versao_lida: str | None = None,
) -> list[Marcador]:
    """Marca um trecho do texto (RF21, RF22 e RF24). Na repetição (RF23), marca todas as
    ocorrências do trecho, ligadas pelo mesmo grupo."""
    if redacao.formato != "texto":
        raise ErroDeRegra(
            _("Esta redação foi enviada em PDF: marque uma área da página."),
            codigo="formato_errado",
        )
    texto = redacao.texto
    if not 0 <= inicio < fim <= len(texto):
        raise ErroDeRegra(_("Selecione um trecho do texto da redação."), codigo="trecho_invalido")
    if not texto[inicio:fim].strip():
        raise ErroDeRegra(_("Selecione um trecho com alguma palavra."), codigo="trecho_vazio")
    comentario = _comentario(comentario, TAMANHO_MAXIMO_COMENTARIO_MARCADOR)
    correcao = _correcao_para_editar(professor, redacao, versao_lida)
    if tipo.codigo != TIPO_REPETICAO:
        _checar_quantidade(correcao, 1)
        return [
            Marcador.objects.create(
                correcao=correcao, tipo=tipo, inicio=inicio, fim=fim, comentario=comentario
            )
        ]
    posicoes = marcacao.ocorrencias(texto, texto[inicio:fim]) or [(inicio, fim)]
    if (inicio, fim) not in posicoes:
        # O trecho selecionado não é palavra inteira: marca só ele.
        posicoes = [(inicio, fim)]
    _checar_quantidade(correcao, len(posicoes))
    grupo = uuid.uuid4()
    return Marcador.objects.bulk_create(
        Marcador(
            correcao=correcao,
            tipo=tipo,
            inicio=comeco,
            fim=final,
            comentario=comentario,
            grupo=grupo,
        )
        for comeco, final in posicoes
    )


@transaction.atomic
def marcar_area(
    professor,
    redacao,
    *,
    tipo: MarcadorTipo,
    pagina: int,
    x: float,
    y: float,
    largura: float,
    altura: float,
    comentario: str = "",
    versao_lida: str | None = None,
) -> Marcador:
    """Marca uma área de uma página do PDF (RF32), em coordenadas entre 0 e 1."""
    if redacao.formato != "pdf":
        raise ErroDeRegra(
            _("Esta redação foi enviada em texto: marque um trecho."), codigo="formato_errado"
        )
    if not 1 <= pagina <= redacao.pdf_paginas:
        raise ErroDeRegra(_("Essa página não existe no PDF."), codigo="pagina_invalida")
    dentro = x >= 0 and y >= 0 and largura > 0 and altura > 0
    if not (dentro and x + largura <= 1 + FOLGA and y + altura <= 1 + FOLGA):
        raise ErroDeRegra(_("Marque uma área dentro da página."), codigo="area_invalida")
    largura, altura = _caber(x, largura), _caber(y, altura)
    comentario = _comentario(comentario, TAMANHO_MAXIMO_COMENTARIO_MARCADOR)
    correcao = _correcao_para_editar(professor, redacao, versao_lida)
    _checar_quantidade(correcao, 1)
    return Marcador.objects.create(
        correcao=correcao,
        tipo=tipo,
        pagina=pagina,
        x=x,
        y=y,
        largura=largura,
        altura=altura,
        comentario=comentario,
    )


@transaction.atomic
def excluir_marcador(professor, marcador: Marcador) -> int:
    """Apaga o marcador; na repetição, apaga todas as ocorrências do grupo."""
    correcao = _correcao_para_editar(professor, marcador.correcao.redacao)
    marcadores = correcao.marcadores.all()
    if marcador.grupo is not None:
        marcadores = marcadores.filter(grupo=marcador.grupo)
    else:
        marcadores = marcadores.filter(pk=marcador.pk)
    apagados, _por_tabela = marcadores.delete()
    return apagados


# --------------------------------------------------------------------- notas
@transaction.atomic
def salvar_notas(
    professor,
    redacao,
    *,
    notas: dict,
    comentario: str = "",
    motivo_zero: str = "",
    versao_lida: str | None = None,
) -> Correcao:
    """Notas das cinco competências (vazias valem como "ainda não dei") e comentário
    geral (RF25). Com um motivo de nota zero, as cinco ficam 0 (ADR 0054). Mudança de
    nota é auditada, sem os valores."""
    if motivo_zero:
        if motivo_zero not in MotivoZero.values:
            raise ErroDeRegra(
                _("Escolha um motivo de nota zero da lista."), codigo="motivo_invalido"
            )
        notas = dict.fromkeys(COMPETENCIAS, 0)
    for campo in COMPETENCIAS:
        valor = notas.get(campo)
        if valor is not None and valor not in NOTAS_VALIDAS:
            raise ErroDeRegra(
                _("Cada competência vale 0, 40, 80, 120, 160 ou 200."), codigo="nota_invalida"
            )
    comentario = _comentario(comentario, TAMANHO_MAXIMO_COMENTARIO)
    correcao = _correcao_para_editar(professor, redacao, versao_lida)
    antes = correcao.notas()
    for campo in COMPETENCIAS:
        setattr(correcao, campo, notas.get(campo))
    correcao.comentario = comentario
    correcao.motivo_zero = motivo_zero
    correcao.save()
    if correcao.notas() != antes:
        registrar_evento(TipoEvento.NOTA_ALTERADA, ator=professor, alvo=correcao)
    correcao.refresh_from_db(fields=["nota_final"])
    return correcao


# ---------------------------------------------------------- concluir e reabrir
@transaction.atomic
def concluir(professor, redacao) -> Correcao:
    """RF26: com as cinco notas, a correção fica pronta e o aluno vê o resultado."""
    correcao = _correcao_para_editar(professor, redacao)
    if None in correcao.notas():
        raise ErroDeRegra(
            _("Para concluir, dê as cinco notas. O rodapé mostra quantas faltam."),
            codigo="notas_incompletas",
        )
    correcao.concluida_em = timezone.now()
    correcao.save(update_fields=["concluida_em", "atualizado_em"])
    redacoes.concluir_correcao(redacao)
    avisar(
        [redacao.aluno_id],
        TipoAviso.CORRECAO_CONCLUIDA,
        _("A correção da sua redação ficou pronta."),
        url=reverse("correcao:resultado", args=[redacao.pk]),
    )
    if correcao.email_enviado_em is None:
        transaction.on_commit(lambda: _enviar_email_de_correcao(correcao.pk, redacao))
    return correcao


def _enviar_email_de_correcao(correcao_id: int, redacao) -> None:
    """Email ao aluno, uma vez por redação (ADR 0052): sem nota, comentário, tema, turma
    nem professor, só o link, que pede login. A correção já está gravada: se o envio
    falhar, fica no log (só com o id) e uma nova conclusão tenta de novo."""
    try:
        aluno = redacao.aluno
        if not aluno.is_active:
            return
        url = reverse("correcao:resultado", args=[redacao.pk])
        enviar_email(
            "correcao_concluida",
            aluno.email,
            _("[Escriba] A correção da sua redação ficou pronta"),
            {"nome": aluno.nome, "url_correcao": f"{settings.SITE_URL}{url}"},
        )
    except Exception:
        logger.exception("Falha no email da correção %s", correcao_id)
        return
    Correcao.objects.filter(pk=correcao_id).update(email_enviado_em=timezone.now())


@transaction.atomic
def reabrir(professor, redacao) -> Correcao:
    """RF26: volta ao rascunho para ajustar; o aluno deixa de ver até concluir de novo."""
    if not politicas.pode_corrigir(professor, redacao):
        raise ErroDeRegra(
            _("Só o professor da turma corrige esta redação."), codigo="sem_permissao"
        )
    correcao = Correcao.objects.select_for_update().get(redacao=redacao)
    redacoes.reabrir_correcao(redacao)
    correcao.concluida_em = None
    correcao.save(update_fields=["concluida_em", "atualizado_em"])
    avisar(
        [redacao.aluno_id],
        TipoAviso.CORRECAO_REABERTA,
        _("O professor reabriu a correção da sua redação para ajustes."),
        url=reverse("redacoes:detalhe", args=[redacao.pk]),
    )
    return correcao


# ---------------------------------------------------------------- resultado
def pdf_marcado(redacao, correcao: Correcao) -> bytes:
    """RF33: o PDF da redação com as áreas marcadas desenhadas sobre as páginas, cada
    uma com o número e a sigla do tipo. O desenho roda no processo isolado."""
    marcadores = list(correcao.marcadores.select_related("tipo").filter(pagina__isnull=False))
    numeros = marcacao.numerar(marcadores)
    areas = [
        {
            "pagina": m.pagina,
            "x": m.x,
            "y": m.y,
            "largura": m.largura,
            "altura": m.altura,
            "cor": m.tipo.cor,
            "rotulo": f"{numeros[m.pk]} {m.tipo.sigla}",
        }
        for m in marcadores
    ]
    return redacoes.desenhar_areas(redacao, areas)


# ---------------------------------------------------------------- denúncia
def conteudo_para_denuncia(user, redacao_id: int) -> tuple[int, str] | None:
    """Para o canal de denúncia (ADR 0020): o id da correção e uma cópia dos comentários
    dela, se `user` a vê (o aluno, só concluída). None se não a vê."""
    correcao = (
        Correcao.objects.visiveis_para(user)
        .filter(redacao_id=redacao_id)
        .prefetch_related("marcadores__tipo")
        .first()
    )
    if correcao is None:
        return None
    linhas = []
    if correcao.comentario:
        linhas.append(_("Comentário geral: %(texto)s") % {"texto": correcao.comentario})
    for numero, marcador in enumerate(correcao.marcadores.all(), 1):
        if marcador.comentario:
            linhas.append(f"{numero} {marcador.tipo.sigla}: {marcador.comentario}")
    return correcao.pk, "\n".join(linhas)


# ------------------------------------------------- reescrita (ADR 0051)
def resumo_para_reescrita(user, redacao) -> dict:
    """Notas, comentário geral e marcadores de uma versão, para quem reescreve. Só o
    autor e só a correção concluída; fora disso, vazio (RN14)."""
    correcao = (
        Correcao.objects.visiveis_para(user)
        .filter(redacao=redacao, redacao__aluno=user)
        .select_related("redacao")
        .first()
    )
    if correcao is None:
        return {"correcao": None}
    marcadores = list(correcao.marcadores.select_related("tipo"))
    for numero, marcador in enumerate(marcadores, 1):
        marcador.numero = numero
        if marcador.no_texto:
            marcador.trecho = correcao.redacao.texto[marcador.inicio : marcador.fim]
    return {
        "correcao": correcao,
        "redacao": redacao,
        "marcadores": marcadores,
        "notas": list(zip(range(1, 6), correcao.notas(), strict=True)),
        "motivo_zero": MOTIVOS.get(correcao.motivo_zero),
    }


# ------------------------------------------------- acesso aos dados (LGPD)
def correcoes_do_aluno(aluno_id: int) -> dict[int, dict]:
    """As correções concluídas das redações do aluno, por id da redação. Rascunho fica
    de fora, como na tela do aluno (RN14)."""
    consulta = Correcao.objects.filter(
        redacao__aluno_id=aluno_id, concluida_em__isnull=False
    ).prefetch_related("marcadores__tipo")
    return {
        correcao.redacao_id: {
            "concluida_em": correcao.concluida_em.isoformat(),
            "notas": {f"competencia_{n}": getattr(correcao, f"nota_c{n}") for n in range(1, 6)},
            "nota_final": correcao.nota_final,
            "motivo_nota_zero": str(correcao.get_motivo_zero_display()),
            "comentario_geral": correcao.comentario,
            "marcadores": [
                {"tipo": str(marcador.tipo.nome), "comentario": marcador.comentario}
                for marcador in correcao.marcadores.all()
            ],
        }
        for correcao in consulta
    }
