"""Interface pública do módulo atividades.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.

As operações que mudam estado ficam aqui, com a regra de negócio e a auditoria.
As views checam a política antes (403) e o escopo (404); os serviços checam de
novo, com a linha travada por `select_for_update()`, e levantam `ErroDeRegra`
quando a operação não cabe mais.

Imagens dos textos motivadores (ADR 0017, 0019 e 0030): o tipo é conferido pelos
primeiros bytes (não pela extensão nem pelo Content-Type do navegador), a imagem
é regravada sem metadados (EXIF, XMP, comentários), com a orientação já aplicada,
o arquivo vai para fora da pasta pública com nome UUID e só sai pela view
autenticada. Arquivo trocado ou apagado sai do disco só depois do commit; se a
gravação no banco falha, o arquivo novo é apagado na hora.
"""

import io
import uuid
from collections.abc import Iterable
from datetime import datetime, timedelta

from django.core.files import File
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import models, transaction
from django.urls import reverse
from django.utils import formats, timezone
from django.utils.translation import gettext as _
from PIL import Image, ImageOps, UnidentifiedImageError

from escriba.contas import servicos as contas
from escriba.contas.servicos import ErroDeRegra
from escriba.nucleo.servicos import TipoAviso, TipoEvento, avisar, registrar_evento

from . import politicas
from .models import (
    TAMANHO_MAXIMO_TEXTO,
    Atividade,
    AtividadeTextoMotivador,
    AtividadeTurma,
    PrazoIndividual,
    TextoMotivador,
)

__all__ = [
    "COTA_DE_IMAGENS",
    "MAXIMO_DE_TEXTOS",
    "TAMANHO_MAXIMO_IMAGEM",
    "TAMANHO_MAXIMO_TEXTO",
    "ErroDeRegra",
    "abrir_imagem",
    "atividades_visiveis_para",
    "avisar_prazos_encerrados",
    "criar_atividade",
    "criar_texto",
    "dados_do_usuario",
    "duplicar_texto",
    "editar_atividade",
    "editar_texto",
    "estender_prazo",
    "excluir_texto",
    "prazo_do_aluno",
    "prazos_do_aluno",
    "prazos_estendidos",
    "prazos_estendidos_depois_de",
    "remover_prazo_estendido",
    "tipo_da_imagem",
]

TAMANHO_MAXIMO_IMAGEM = 5 * 1024 * 1024  # 5 MiB
PASTA_DAS_IMAGENS = "textos_motivadores"
_EXTENSOES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
# Cota do banco de textos de cada professor (ADR 0068).
MAXIMO_DE_TEXTOS = 200
COTA_DE_IMAGENS = 500 * 1024 * 1024  # 500 MiB


# ---------------------------------------------------------------- imagens
def tipo_da_imagem(cabecalho: bytes) -> str | None:
    """Tipo real pela assinatura do arquivo: PNG, JPEG ou WebP; outro dá None."""
    if cabecalho.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if cabecalho.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if cabecalho[:4] == b"RIFF" and cabecalho[8:12] == b"WEBP":
        return "image/webp"
    return None


def _validar_imagem(arquivo) -> str:
    if arquivo.size > TAMANHO_MAXIMO_IMAGEM:
        raise ErroDeRegra(
            _("A imagem passa de 5 MB. Envie um arquivo menor."), codigo="imagem_grande"
        )
    arquivo.seek(0)
    tipo = tipo_da_imagem(arquivo.read(12))
    arquivo.seek(0)
    if tipo is None:
        raise ErroDeRegra(
            _("A imagem precisa ser PNG, JPEG ou WebP."), codigo="imagem_formato_invalido"
        )
    return tipo


_FORMATOS = {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP"}
_QUALIDADE = {"image/jpeg": 90, "image/webp": 90}


# Uma imagem pequena em bytes pode ter pixels demais para a memória (ADR 0066).
MAXIMO_DE_PIXELS = 40_000_000


def _sem_metadados(arquivo, tipo: str) -> ContentFile:
    """Regrava a imagem sem os blocos de metadados (ADR 0030), como o EXIF com o local
    da foto. A orientação do EXIF é aplicada nos pixels antes, para a imagem não girar.
    Fica o primeiro quadro (WebP animado vira imagem parada). Imagem que não abre ou
    que é grande demais para decodificar é recusada."""
    arquivo.seek(0)
    try:
        with Image.open(arquivo) as original:
            if original.width * original.height > MAXIMO_DE_PIXELS:
                raise ErroDeRegra(
                    _("A imagem tem pixels demais. Reduza a largura e a altura e envie de novo."),
                    codigo="imagem_com_pixels_demais",
                )
            original.load()
            imagem = ImageOps.exif_transpose(original)
            # O que a gravação copiaria sozinha (EXIF, XMP, comentário) fica de fora; só o
            # que muda a aparência continua (ADR 0067).
            imagem.info = {
                chave: imagem.info[chave]
                for chave in ("icc_profile", "transparency")
                if chave in imagem.info
            }
            saida = io.BytesIO()
            opcoes = {"quality": _QUALIDADE[tipo]} if tipo in _QUALIDADE else {}
            imagem.save(saida, format=_FORMATOS[tipo], **opcoes)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as erro:
        raise ErroDeRegra(
            _("Não foi possível ler a imagem. Envie outro arquivo."), codigo="imagem_ilegivel"
        ) from erro
    return ContentFile(saida.getvalue(), name=arquivo.name)


def _guardar(arquivo, tipo: str) -> str:
    nome = f"{PASTA_DAS_IMAGENS}/{uuid.uuid4().hex}.{_EXTENSOES[tipo]}"
    return default_storage.save(nome, arquivo)


def _apagar_depois_do_commit(nome: str | None) -> None:
    if nome:
        transaction.on_commit(lambda: default_storage.delete(nome))


def abrir_imagem(texto: TextoMotivador):
    """Arquivo da imagem, para a view autenticada servir (ADR 0017)."""
    return default_storage.open(texto.imagem_nome, "rb")


def atividades_visiveis_para(user):
    """Escopo das atividades (ADR 0017), para os módulos de cima: professor, as dele e
    as das turmas dele; aluno aprovado, as já iniciadas da turma; os demais, nada."""
    return Atividade.objects.visiveis_para(user)


def dados_do_usuario(usuario_id: int) -> tuple[dict, dict[str, str]]:
    """O que a pessoa criou (atividades e textos), para o pedido de acesso aos dados.

    Devolve os dados e os arquivos: nome dentro do pacote -> nome no armazenamento."""
    arquivos = {}
    textos = []
    for texto in TextoMotivador.objects.filter(autor_id=usuario_id).order_by("criado_em", "id"):
        item = {
            "titulo": texto.titulo,
            "texto": texto.texto,
            "descricao_da_imagem": texto.imagem_descricao,
            "criado_em": texto.criado_em.isoformat(),
        }
        if texto.imagem_nome:
            extensao = texto.imagem_tipo.rsplit("/", 1)[-1]
            item["imagem"] = f"imagens/texto-{texto.pk}.{extensao}"
            arquivos[item["imagem"]] = texto.imagem_nome
        textos.append(item)
    criadas = [
        {
            "tema": atividade.tema,
            "inicio_em": atividade.inicio_em.isoformat(),
            "prazo_em": atividade.prazo_em.isoformat(),
        }
        for atividade in Atividade.objects.filter(autor_id=usuario_id).order_by("criado_em", "id")
    ]
    # O aluno ainda não vê a atividade que não começou, e o pacote vai para ele (ADR 0067).
    agora = timezone.now()
    prazos = [
        {
            "tema": linha.atividade.tema if linha.atividade.inicio_em <= agora else None,
            "prazo_em": linha.prazo_em.isoformat(),
        }
        for linha in PrazoIndividual.objects.filter(aluno_id=usuario_id)
        .select_related("atividade")
        .order_by("prazo_em", "id")
    ]
    dados = {
        "atividades_criadas": criadas,
        "textos_motivadores": textos,
        "prazos_estendidos": prazos,
    }
    return dados, arquivos


# ------------------------------------------------------ textos motivadores
def _checar_cota(autor, *, texto_novo: bool, bytes_novos: int, no_lugar_de=None) -> None:
    """Quantidade de textos e soma das imagens do professor (ADR 0068). Chame dentro
    da transação: a conta fica travada, para dois envios não passarem juntos.
    `no_lugar_de` é o texto cuja imagem vai ser trocada."""
    contas.travar_conta(autor)
    textos = TextoMotivador.objects.filter(autor=autor)
    if texto_novo and textos.count() >= MAXIMO_DE_TEXTOS:
        raise ErroDeRegra(
            _(
                "Seu banco chegou ao limite de %(limite)s textos motivadores. Exclua um que "
                "nenhuma atividade usa para criar outro."
            )
            % {"limite": MAXIMO_DE_TEXTOS},
            codigo="cota_de_textos",
        )
    if not bytes_novos:
        return
    if no_lugar_de is not None:
        textos = textos.exclude(pk=no_lugar_de.pk)
    usado = textos.aggregate(total=models.Sum("imagem_tamanho"))["total"] or 0
    if usado + bytes_novos > COTA_DE_IMAGENS:
        raise ErroDeRegra(
            _(
                "Suas imagens chegaram ao limite de 500 MB. Exclua um texto com imagem que "
                "nenhuma atividade usa ou envie uma imagem menor."
            ),
            codigo="cota_de_imagens",
        )


def _limpar(titulo: str, texto: str, descricao: str) -> tuple[str, str, str]:
    titulo, descricao = titulo.strip(), descricao.strip()
    texto = texto.replace("\r\n", "\n").strip()
    if not titulo:
        raise ErroDeRegra(_("Dê um título ao texto motivador."), codigo="texto_sem_titulo")
    if len(texto) > TAMANHO_MAXIMO_TEXTO:
        raise ErroDeRegra(
            _("O texto passa de %(limite)s caracteres.") % {"limite": TAMANHO_MAXIMO_TEXTO},
            codigo="texto_longo",
        )
    return titulo, texto, descricao


def _checar_conteudo(texto: str, tem_imagem: bool, descricao: str) -> None:
    if not texto and not tem_imagem:
        raise ErroDeRegra(_("Escreva um texto, envie uma imagem ou os dois."), codigo="texto_vazio")
    if tem_imagem and not descricao:
        raise ErroDeRegra(
            _("Descreva a imagem para quem usa leitor de tela."), codigo="imagem_sem_descricao"
        )


def criar_texto(
    autor, *, titulo: str, texto: str = "", imagem=None, imagem_descricao: str = ""
) -> TextoMotivador:
    """Cria um texto motivador no banco pessoal do professor (RF08 e RF34)."""
    if not politicas.pode_gerenciar_atividades(autor):
        raise ErroDeRegra(
            _("Só professor aprovado cria textos motivadores."), codigo="sem_permissao"
        )
    titulo, texto, imagem_descricao = _limpar(titulo, texto, imagem_descricao)
    _checar_conteudo(texto, imagem is not None, imagem_descricao)
    tipo = _validar_imagem(imagem) if imagem is not None else None
    if imagem is not None:
        imagem = _sem_metadados(imagem, tipo)
    nome = None
    try:
        with transaction.atomic():
            _checar_cota(
                autor, texto_novo=True, bytes_novos=imagem.size if imagem is not None else 0
            )
            nome = _guardar(imagem, tipo) if imagem is not None else None
            return TextoMotivador.objects.create(
                autor=autor,
                titulo=titulo,
                texto=texto,
                imagem_nome=nome,
                imagem_tipo=tipo,
                imagem_tamanho=imagem.size if imagem is not None else None,
                imagem_descricao=imagem_descricao if imagem is not None else None,
            )
    except BaseException:
        if nome:
            default_storage.delete(nome)
        raise


def editar_texto(
    autor,
    texto_motivador: TextoMotivador,
    *,
    titulo: str,
    texto: str = "",
    imagem=None,
    remover_imagem: bool = False,
    imagem_descricao: str = "",
) -> TextoMotivador:
    """Edita o texto enquanto nenhuma atividade que o usa começou (regra decidida 2
    do ADR 0018). Imagem nova substitui a antiga; a antiga sai do disco no commit."""
    titulo, texto, imagem_descricao = _limpar(titulo, texto, imagem_descricao)
    tipo = _validar_imagem(imagem) if imagem is not None else None
    if imagem is not None:
        imagem = _sem_metadados(imagem, tipo)
    nome_novo = _guardar(imagem, tipo) if imagem is not None else None
    try:
        with transaction.atomic():
            atual = TextoMotivador.objects.select_for_update().get(pk=texto_motivador.pk)
            if not politicas.pode_editar_texto(
                autor, atual, em_uso_iniciado=atual.em_uso_iniciado()
            ):
                raise ErroDeRegra(
                    _("Este texto já está numa atividade iniciada. Duplique-o para fazer outro."),
                    codigo="texto_em_atividade_iniciada",
                )
            if imagem is not None:
                _checar_cota(autor, texto_novo=False, bytes_novos=imagem.size, no_lugar_de=atual)
            nome_antigo = atual.imagem_nome
            if nome_novo is not None:
                atual.imagem_nome, atual.imagem_tipo = nome_novo, tipo
                atual.imagem_tamanho = imagem.size
            elif remover_imagem:
                atual.imagem_nome = atual.imagem_tipo = atual.imagem_tamanho = None
            tem_imagem = atual.imagem_nome is not None
            _checar_conteudo(texto, tem_imagem, imagem_descricao)
            atual.titulo, atual.texto = titulo, texto
            atual.imagem_descricao = imagem_descricao if tem_imagem else None
            atual.save()
            if nome_antigo != atual.imagem_nome:
                _apagar_depois_do_commit(nome_antigo)
            return atual
    except BaseException:
        if nome_novo:
            default_storage.delete(nome_novo)
        raise


def duplicar_texto(autor, original: TextoMotivador) -> TextoMotivador:
    """Cópia no banco pessoal de quem duplica, com arquivo próprio para a imagem: a
    cópia é editável mesmo que o original esteja em uso (regra decidida 2)."""
    if not politicas.pode_gerenciar_atividades(autor):
        raise ErroDeRegra(
            _("Só professor aprovado duplica textos motivadores."), codigo="sem_permissao"
        )
    nome = None
    try:
        with transaction.atomic():
            _checar_cota(autor, texto_novo=True, bytes_novos=original.imagem_tamanho or 0)
            if original.imagem_nome is not None:
                with abrir_imagem(original) as arquivo:
                    nome = _guardar(File(arquivo), original.imagem_tipo)
            return TextoMotivador.objects.create(
                autor=autor,
                titulo=f"{original.titulo} (cópia)"[:150],
                texto=original.texto,
                imagem_nome=nome,
                imagem_tipo=original.imagem_tipo,
                imagem_tamanho=original.imagem_tamanho,
                imagem_descricao=original.imagem_descricao,
            )
    except BaseException:
        if nome:
            default_storage.delete(nome)
        raise


@transaction.atomic
def excluir_texto(autor, texto_motivador: TextoMotivador) -> None:
    """Apaga o texto que nenhuma atividade usa; a imagem sai do disco no commit."""
    atual = TextoMotivador.objects.select_for_update().get(pk=texto_motivador.pk)
    if not politicas.pode_excluir_texto(autor, atual, em_uso=atual.atividades.exists()):
        raise ErroDeRegra(
            _("Este texto está em uso numa atividade e não pode ser excluído."),
            codigo="texto_em_uso",
        )
    _apagar_depois_do_commit(atual.imagem_nome)
    atual.delete()


# --------------------------------------------------------------- atividades
# Datas muito distantes não podem ser lidas de volta do banco (ADR 0066).
PRAZO_MAIS_DISTANTE = timedelta(days=2 * 365)
INICIO_MAIS_ANTIGO = timedelta(days=365)


def _checar_prazo_maximo(prazo_em, agora) -> None:
    if prazo_em > agora + PRAZO_MAIS_DISTANTE:
        raise ErroDeRegra(
            _("O prazo pode ir até dois anos a partir de hoje."), codigo="prazo_distante"
        )


def _checar_inicio_minimo(inicio_em, agora) -> None:
    if inicio_em < agora - INICIO_MAIS_ANTIGO:
        raise ErroDeRegra(_("O início pode ser, no máximo, um ano atrás."), codigo="inicio_antigo")


def _checar_datas(inicio_em, prazo_em, agora) -> None:
    _checar_prazo_maximo(prazo_em, agora)
    if prazo_em <= agora:
        raise ErroDeRegra(_("O prazo precisa ser depois de agora."), codigo="prazo_no_passado")
    if inicio_em >= prazo_em:
        raise ErroDeRegra(
            _("O início precisa ser antes do prazo."), codigo="inicio_depois_do_prazo"
        )


def _checar_turmas(autor, turmas) -> list[int]:
    ids = list(dict.fromkeys(turma.pk for turma in turmas))
    if not ids:
        raise ErroDeRegra(_("Escolha ao menos uma turma."), codigo="sem_turma")
    validas = set(
        contas.turmas_ativas_do_professor(autor).filter(pk__in=ids).values_list("pk", flat=True)
    )
    if validas != set(ids):
        raise ErroDeRegra(
            _("Escolha só turmas suas que não estejam arquivadas."), codigo="turma_invalida"
        )
    return ids


def _checar_textos(autor, textos) -> list[int]:
    ids = list(dict.fromkeys(texto.pk for texto in textos))
    if not ids:
        raise ErroDeRegra(_("Escolha ao menos um texto motivador."), codigo="sem_texto_motivador")
    if TextoMotivador.objects.filter(autor=autor, pk__in=ids).count() != len(ids):
        raise ErroDeRegra(_("Escolha só textos do seu banco."), codigo="texto_motivador_invalido")
    return ids


def _gravar_textos(atividade: Atividade, ids: list[int]) -> None:
    """Põe os textos na ordem pedida. A unicidade da ordem é adiável (ADR 0018), então
    trocar dois de lugar não esbarra na repetição do meio do caminho."""
    vinculos = {v.texto_id: v for v in AtividadeTextoMotivador.objects.filter(atividade=atividade)}
    AtividadeTextoMotivador.objects.filter(atividade=atividade).exclude(texto_id__in=ids).delete()
    for ordem, texto_id in enumerate(ids, 1):
        vinculo = vinculos.get(texto_id)
        if vinculo is None:
            AtividadeTextoMotivador.objects.create(
                atividade=atividade, texto_id=texto_id, ordem=ordem
            )
        elif vinculo.ordem != ordem:
            vinculo.ordem = ordem
            vinculo.save(update_fields=["ordem"])


@transaction.atomic
def criar_atividade(
    autor,
    *,
    tema: str,
    inicio_em,
    prazo_em,
    turmas: Iterable,
    textos: Iterable,
) -> Atividade:
    """RF07 e RN03: tema, início, prazo, ao menos uma turma própria e ativa e ao menos
    um texto do banco do professor, na ordem escolhida."""
    if not politicas.pode_gerenciar_atividades(autor):
        raise ErroDeRegra(_("Só professor aprovado cria atividades."), codigo="sem_permissao")
    tema = tema.strip()
    if not tema:
        raise ErroDeRegra(_("Escreva o tema da atividade."), codigo="tema_vazio")
    agora = timezone.now()
    _checar_inicio_minimo(inicio_em, agora)
    _checar_datas(inicio_em, prazo_em, agora)
    turma_ids = _checar_turmas(autor, turmas)
    texto_ids = _checar_textos(autor, textos)
    atividade = Atividade.objects.create(
        autor=autor, tema=tema, inicio_em=inicio_em, prazo_em=prazo_em
    )
    AtividadeTurma.objects.bulk_create(
        AtividadeTurma(atividade=atividade, turma_id=turma_id) for turma_id in turma_ids
    )
    _gravar_textos(atividade, texto_ids)
    return atividade


@transaction.atomic
def editar_atividade(
    autor,
    atividade: Atividade,
    *,
    tema: str,
    inicio_em,
    prazo_em,
    turmas: Iterable,
    textos: Iterable,
) -> Atividade:
    """RF09. Só o autor edita (RN13). Antes do início muda tudo; depois, só o prazo
    e os textos. O prazo nunca vai para antes de agora, e a mudança é auditada
    (regra decidida 3 do ADR 0018)."""
    atual = Atividade.objects.select_for_update().get(pk=atividade.pk)
    if not politicas.pode_editar_atividade(autor, atual):
        raise ErroDeRegra(_("Só quem criou a atividade pode editá-la."), codigo="sem_permissao")
    agora = timezone.now()
    tema = tema.strip()
    turmas = list(turmas)
    if politicas.pode_mudar_turmas_e_inicio(atual, agora):
        if not tema:
            raise ErroDeRegra(_("Escreva o tema da atividade."), codigo="tema_vazio")
        _checar_inicio_minimo(inicio_em, agora)
        _checar_datas(inicio_em, prazo_em, agora)
        turma_ids = _checar_turmas(autor, turmas)
        atual.tema, atual.inicio_em = tema, inicio_em
        AtividadeTurma.objects.filter(atividade=atual).exclude(turma_id__in=turma_ids).delete()
        existentes = set(atual.turmas.values_list("pk", flat=True))
        AtividadeTurma.objects.bulk_create(
            AtividadeTurma(atividade=atual, turma_id=turma_id)
            for turma_id in turma_ids
            if turma_id not in existentes
        )
    else:
        mudou = (
            tema != atual.tema
            or inicio_em != atual.inicio_em
            or {turma.pk for turma in turmas} != set(atual.turmas.values_list("pk", flat=True))
        )
        if mudou:
            raise ErroDeRegra(
                _("A atividade já começou: só o prazo e os textos motivadores podem mudar."),
                codigo="atividade_iniciada",
            )
        _checar_datas(atual.inicio_em, prazo_em, agora)
    _gravar_textos(atual, _checar_textos(autor, textos))
    prazo_antigo = atual.prazo_em
    atual.prazo_em = prazo_em
    atual.save()
    if prazo_em != prazo_antigo:
        registrar_evento(TipoEvento.ATIVIDADE_PRAZO_ALTERADO, ator=autor, alvo=atual)
    return atual


# -------------------------------------------------- prazo individual (ADR 0058)
def prazos_do_aluno(aluno_id: int, atividades: Iterable[Atividade]) -> dict[int, datetime]:
    """O prazo que vale para o aluno em cada atividade: o da atividade ou, se for
    depois, o que o professor estendeu para ele."""
    prazos = {atividade.pk: atividade.prazo_em for atividade in atividades}
    estendidos = PrazoIndividual.objects.filter(aluno_id=aluno_id, atividade_id__in=prazos)
    for atividade_id, prazo_em in estendidos.values_list("atividade_id", "prazo_em"):
        prazos[atividade_id] = max(prazos[atividade_id], prazo_em)
    return prazos


def prazos_estendidos_depois_de(limite: datetime) -> list[tuple[int, int]]:
    """Os pares (aluno, atividade) com prazo estendido ainda depois de `limite`."""
    return list(
        PrazoIndividual.objects.filter(prazo_em__gte=limite).values_list("aluno_id", "atividade_id")
    )


def prazo_do_aluno(atividade: Atividade, aluno_id: int) -> datetime:
    return prazos_do_aluno(aluno_id, [atividade])[atividade.pk]


def prazos_estendidos(atividade: Atividade, aluno_ids: Iterable[int]) -> dict[int, datetime]:
    """Os prazos estendidos que ainda valem (depois do prazo da atividade), por aluno."""
    return dict(
        PrazoIndividual.objects.filter(
            atividade=atividade, aluno_id__in=aluno_ids, prazo_em__gt=atividade.prazo_em
        ).values_list("aluno_id", "prazo_em")
    )


def _travar_para_o_prazo(professor, atividade: Atividade, aluno_id: int) -> Atividade:
    """Quem muda o prazo de um aluno é o professor atual da turma dele, entre as
    turmas da atividade."""
    atual = Atividade.objects.select_for_update().get(pk=atividade.pk)
    if not contas.alunos_do_professor(professor, atual.turmas.all()).filter(pk=aluno_id).exists():
        raise ErroDeRegra(
            _("Só o professor da turma do aluno muda o prazo dele."), codigo="sem_permissao"
        )
    return atual


def _avisar_o_aluno(atividade: Atividade, aluno_id: int, texto: str) -> None:
    # Antes do início o aluno não vê a atividade, e o aviso citaria o tema.
    if atividade.inicio_em > timezone.now():
        return
    avisar(
        [aluno_id],
        TipoAviso.PRAZO_INDIVIDUAL,
        texto,
        url=reverse("atividades:atividade_detalhe", args=[atividade.pk]),
    )


@transaction.atomic
def estender_prazo(professor, atividade: Atividade, aluno_id: int, prazo_em: datetime) -> None:
    """Dá a um aluno um prazo depois do da atividade (ADR 0058). Quem chama confere
    antes se a correção da redação dele já começou (`redacoes.estender_prazo`)."""
    atual = _travar_para_o_prazo(professor, atividade, aluno_id)
    _checar_prazo_maximo(prazo_em, timezone.now())
    if prazo_em <= timezone.now():
        raise ErroDeRegra(_("O prazo precisa ser depois de agora."), codigo="prazo_no_passado")
    if prazo_em <= atual.prazo_em:
        raise ErroDeRegra(
            _("O novo prazo precisa ser depois do prazo da atividade."),
            codigo="prazo_antes_do_da_atividade",
        )
    anterior = PrazoIndividual.objects.filter(atividade=atual, aluno_id=aluno_id).first()
    if anterior is not None and anterior.prazo_em == prazo_em:
        return
    PrazoIndividual.objects.update_or_create(
        atividade=atual, aluno_id=aluno_id, defaults={"prazo_em": prazo_em}
    )
    registrar_evento(
        TipoEvento.PRAZO_INDIVIDUAL_ALTERADO,
        ator=professor,
        alvo=atual,
        dados={"aluno_id": aluno_id},
    )
    _avisar_o_aluno(
        atual,
        aluno_id,
        _("Seu prazo na atividade “%(tema)s” foi estendido até %(prazo)s.")
        % {
            "tema": atual.tema[:100],
            "prazo": formats.date_format(timezone.localtime(prazo_em), "d/m/Y H:i"),
        },
    )


@transaction.atomic
def remover_prazo_estendido(professor, atividade: Atividade, aluno_id: int) -> None:
    """O aluno volta a ter o prazo da atividade. O que ele já enviou fica."""
    atual = _travar_para_o_prazo(professor, atividade, aluno_id)
    if not PrazoIndividual.objects.filter(atividade=atual, aluno_id=aluno_id).delete()[0]:
        raise ErroDeRegra(_("Este aluno não tem prazo estendido."), codigo="sem_prazo_estendido")
    registrar_evento(
        TipoEvento.PRAZO_INDIVIDUAL_REMOVIDO,
        ator=professor,
        alvo=atual,
        dados={"aluno_id": aluno_id},
    )
    _avisar_o_aluno(
        atual,
        aluno_id,
        _("Seu prazo estendido na atividade “%(tema)s” foi cancelado.")
        % {"tema": atual.tema[:100]},
    )


# ------------------------------------------------------- prazo encerrado (ADR 0047)
JANELA_DO_AVISO_DE_PRAZO = timedelta(days=7)


def avisar_prazos_encerrados(*, agora: datetime | None = None) -> int:
    """Avisa o autor das atividades cujo prazo terminou nos últimos 7 dias: a partir
    daí as redações podem ser corrigidas (RN10). A chave (atividade e prazo) impede
    avisar duas vezes, mesmo se o comando rodar várias vezes ou o prazo mudar.
    Devolve quantas atividades entraram na conta."""
    agora = agora or timezone.now()
    encerradas = Atividade.objects.filter(
        prazo_em__lte=agora, prazo_em__gt=agora - JANELA_DO_AVISO_DE_PRAZO
    )
    quantidade = 0
    for atividade in encerradas:
        avisar(
            [atividade.autor_id],
            TipoAviso.PRAZO_ENCERRADO,
            _("O prazo da atividade “%(tema)s” terminou. Já dá para corrigir as redações.")
            % {"tema": atividade.tema[:100]},
            url=reverse("atividades:atividade_detalhe", args=[atividade.pk]),
            chave=f"prazo:{atividade.pk}:{int(atividade.prazo_em.timestamp())}",
        )
        quantidade += 1
    _avisar_prazos_individuais_encerrados(agora)
    return quantidade


def _avisar_prazos_individuais_encerrados(agora: datetime) -> None:
    """Avisa o professor da turma quando acaba o prazo estendido de um aluno: só então
    a redação dele pode ser corrigida (ADR 0058). Sem o nome do aluno (ADR 0047)."""
    encerrados = (
        PrazoIndividual.objects.filter(
            prazo_em__lte=agora,
            prazo_em__gt=agora - JANELA_DO_AVISO_DE_PRAZO,
        )
        .filter(prazo_em__gt=models.F("atividade__prazo_em"))
        .select_related("atividade")
    )
    for linha in encerrados:
        atividade = linha.atividade
        professor_id = contas.professor_do_aluno_id(linha.aluno_id, atividade.turmas.all())
        if professor_id is None:
            continue
        avisar(
            [professor_id],
            TipoAviso.PRAZO_ENCERRADO,
            _("Terminou o prazo estendido de um aluno na atividade “%(tema)s”.")
            % {"tema": atividade.tema[:100]},
            url=reverse("atividades:atividade_detalhe", args=[atividade.pk]),
            chave=f"prazo-aluno:{linha.pk}:{int(linha.prazo_em.timestamp())}",
        )
