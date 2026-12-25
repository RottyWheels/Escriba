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
from dataclasses import dataclass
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
    Categoria,
    PrazoIndividual,
    TextoMotivador,
)

__all__ = [
    "COTA_DE_IMAGENS",
    "MAXIMO_DE_TEXTOS_POR_ATIVIDADE",
    "TAMANHO_MAXIMO_IMAGEM",
    "TAMANHO_MAXIMO_TEXTO",
    "Categoria",
    "DadosDeTexto",
    "ErroDeRegra",
    "Tema",
    "abrir_imagem",
    "atividades_visiveis_para",
    "avisar_prazos_encerrados",
    "criar_atividade",
    "dados_do_usuario",
    "editar_atividade",
    "estender_prazo",
    "prazo_do_aluno",
    "prazos_do_aluno",
    "prazos_estendidos",
    "prazos_estendidos_depois_de",
    "remover_prazo_estendido",
    "tema_para_copiar",
    "temas_do_professor",
    "tipo_da_imagem",
]

TAMANHO_MAXIMO_IMAGEM = 5 * 1024 * 1024  # 5 MiB
PASTA_DAS_IMAGENS = "textos_motivadores"
_EXTENSOES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
MAXIMO_DE_TEXTOS_POR_ATIVIDADE = 10  # ADR 0071
# Soma das imagens dos textos em uso de cada professor (ADR 0068 e 0071).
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
            "tematica": atividade.get_categoria_display(),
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
@dataclass(frozen=True)
class DadosDeTexto:
    """Um texto motivador como veio da tela. `origem` é o texto já gravado de que ele
    partiu: o da própria atividade ou o do tema copiado."""

    titulo: str = ""
    texto: str = ""
    imagem: object = None
    imagem_descricao: str = ""
    remover_imagem: bool = False
    origem: int | None = None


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


def _copiar_imagem(origem: TextoMotivador) -> str:
    try:
        with abrir_imagem(origem) as arquivo:
            return _guardar(File(arquivo), origem.imagem_tipo)
    except FileNotFoundError as erro:
        raise ErroDeRegra(
            _("A imagem deste tema não está mais disponível. Envie outra ou tire o texto."),
            codigo="imagem_ilegivel",
        ) from erro


def _texto_gravado(autor, dados: DadosDeTexto, arquivos_novos: list[str]) -> tuple[int, int]:
    """O id do texto que vai para a atividade e os bytes de imagem acrescentados. O texto
    do próprio autor que não mudou é o mesmo registro; o resto vira um novo, com arquivo
    próprio para a imagem (ADR 0071)."""
    origem = None
    if dados.origem is not None:
        origem = TextoMotivador.objects.visiveis_para(autor).filter(pk=dados.origem).first()
        if origem is None:
            raise ErroDeRegra(
                _("Um dos textos não está mais disponível. Recarregue a página."),
                codigo="texto_motivador_invalido",
            )
    titulo, texto, descricao = _limpar(dados.titulo, dados.texto, dados.imagem_descricao)
    mantem = (
        origem is not None
        and origem.tem_imagem
        and dados.imagem is None
        and not dados.remover_imagem
    )
    tem_imagem = mantem or dados.imagem is not None
    _checar_conteudo(texto, tem_imagem, descricao)
    descricao = descricao if tem_imagem else ""
    if (
        origem is not None
        and origem.autor_id == autor.pk
        and dados.imagem is None
        and mantem == origem.tem_imagem
        and (titulo, texto, descricao)
        == (origem.titulo, origem.texto, origem.imagem_descricao or "")
    ):
        return origem.pk, 0
    nome = tipo = tamanho = None
    if dados.imagem is not None:
        tipo = _validar_imagem(dados.imagem)
        imagem = _sem_metadados(dados.imagem, tipo)
        nome, tamanho = _guardar(imagem, tipo), imagem.size
    elif mantem:
        tipo, tamanho = origem.imagem_tipo, origem.imagem_tamanho
        nome = _copiar_imagem(origem)
    if nome:
        arquivos_novos.append(nome)
    novo = TextoMotivador.objects.create(
        autor=autor,
        titulo=titulo,
        texto=texto,
        imagem_nome=nome,
        imagem_tipo=tipo,
        imagem_tamanho=tamanho,
        imagem_descricao=descricao if tem_imagem else None,
    )
    return novo.pk, tamanho or 0


def _checar_cota(autor) -> None:
    """Soma das imagens em uso do professor (ADR 0068). Chame dentro da transação, com
    a conta travada, depois de gravar."""
    em_uso = TextoMotivador.objects.filter(
        autor=autor, pk__in=AtividadeTextoMotivador.objects.values("texto_id")
    )
    usado = em_uso.aggregate(total=models.Sum("imagem_tamanho"))["total"] or 0
    if usado > COTA_DE_IMAGENS:
        raise ErroDeRegra(
            _("Suas imagens chegaram ao limite de 500 MB. Envie uma imagem menor."),
            codigo="cota_de_imagens",
        )


def _apagar_sem_uso(ids: Iterable[int]) -> None:
    """Texto que saiu da atividade e nenhuma outra usa é apagado, com a imagem."""
    for texto in TextoMotivador.objects.filter(pk__in=ids, atividades__isnull=True):
        _apagar_depois_do_commit(texto.imagem_nome)
        texto.delete()


def _gravar_textos(autor, atividade: Atividade, textos, arquivos_novos: list[str]) -> None:
    textos = list(textos)
    if not textos:
        raise ErroDeRegra(_("Escreva ao menos um texto motivador."), codigo="sem_texto_motivador")
    if len(textos) > MAXIMO_DE_TEXTOS_POR_ATIVIDADE:
        raise ErroDeRegra(
            _("Uma atividade leva até %(limite)s textos motivadores.")
            % {"limite": MAXIMO_DE_TEXTOS_POR_ATIVIDADE},
            codigo="textos_demais",
        )
    gravados = [_texto_gravado(autor, dados, arquivos_novos) for dados in textos]
    antes = set(
        AtividadeTextoMotivador.objects.filter(atividade=atividade).values_list(
            "texto_id", flat=True
        )
    )
    ids = list(dict.fromkeys(pk for pk, _bytes in gravados))
    _ordenar_textos(atividade, ids)
    _apagar_sem_uso(antes - set(ids))
    if any(bytes_novos for _pk, bytes_novos in gravados):
        _checar_cota(autor)


# ------------------------------------------------------------------ temas
@dataclass(frozen=True)
class Tema:
    """O tema de uma atividade, com os textos, para outra atividade copiar (ADR 0071)."""

    atividade: Atividade
    textos: list[TextoMotivador]
    proprio: bool


def _temas_para_copiar(professor):
    """Os seus, abertos ou não, e os de outros professores que já abriram."""
    if not politicas.pode_gerenciar_atividades(professor):
        return Atividade.objects.none()
    return Atividade.objects.filter(
        models.Q(autor=professor) | models.Q(inicio_em__lte=timezone.now())
    )


def tema_para_copiar(professor, atividade_id: int) -> Tema | None:
    atividade = _temas_para_copiar(professor).filter(pk=atividade_id).first()
    if atividade is None:
        return None
    return Tema(atividade, list(atividade.textos_em_ordem()), atividade.autor_id == professor.pk)


def temas_do_professor(professor) -> list[Tema]:
    """Os temas que o professor pode copiar, os dele primeiro e os mais novos antes.
    Temas iguais (mesmo título, temática e textos) aparecem uma vez só."""
    vinculos = models.Prefetch(
        "atividadetextomotivador_set",
        queryset=AtividadeTextoMotivador.objects.select_related("texto").order_by("ordem"),
    )
    atividades = sorted(
        _temas_para_copiar(professor).prefetch_related(vinculos).order_by("-inicio_em", "-id"),
        key=lambda atividade: atividade.autor_id != professor.pk,
    )
    temas, vistos = [], set()
    for atividade in atividades:
        textos = [vinculo.texto for vinculo in atividade.atividadetextomotivador_set.all()]
        marca = (
            atividade.categoria,
            atividade.tema.casefold(),
            tuple((t.titulo, t.texto, t.imagem_descricao, t.imagem_tamanho) for t in textos),
        )
        if marca not in vistos:
            vistos.add(marca)
            temas.append(Tema(atividade, textos, atividade.autor_id == professor.pk))
    return temas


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


def _ordenar_textos(atividade: Atividade, ids: list[int]) -> None:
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


def _checar_categoria(categoria: str) -> str:
    if categoria not in Categoria.values:
        raise ErroDeRegra(_("Escolha a temática da atividade."), codigo="sem_categoria")
    return categoria


def criar_atividade(
    autor,
    *,
    categoria: str,
    tema: str,
    inicio_em,
    prazo_em,
    turmas: Iterable,
    textos: Iterable[DadosDeTexto],
) -> Atividade:
    """RF07 e RN03: temática, tema, início (None abre agora), prazo, ao menos uma turma
    própria e ativa e ao menos um texto motivador, na ordem em que vieram."""
    if not politicas.pode_gerenciar_atividades(autor):
        raise ErroDeRegra(_("Só professor aprovado cria atividades."), codigo="sem_permissao")
    categoria = _checar_categoria(categoria)
    tema = tema.strip()
    if not tema:
        raise ErroDeRegra(_("Escreva o tema da atividade."), codigo="tema_vazio")
    arquivos_novos: list[str] = []
    try:
        with transaction.atomic():
            contas.travar_conta(autor)
            agora = timezone.now()
            inicio_em = inicio_em or agora
            _checar_inicio_minimo(inicio_em, agora)
            _checar_datas(inicio_em, prazo_em, agora)
            turma_ids = _checar_turmas(autor, turmas)
            atividade = Atividade.objects.create(
                autor=autor,
                categoria=categoria,
                tema=tema,
                inicio_em=inicio_em,
                prazo_em=prazo_em,
            )
            AtividadeTurma.objects.bulk_create(
                AtividadeTurma(atividade=atividade, turma_id=turma_id) for turma_id in turma_ids
            )
            _gravar_textos(autor, atividade, textos, arquivos_novos)
            return atividade
    except BaseException:
        for nome in arquivos_novos:
            default_storage.delete(nome)
        raise


def editar_atividade(
    autor,
    atividade: Atividade,
    *,
    categoria: str,
    tema: str,
    inicio_em,
    prazo_em,
    turmas: Iterable,
    textos: Iterable[DadosDeTexto],
) -> Atividade:
    """RF09. Só o autor edita (RN13). Antes do início muda tudo (início None abre agora);
    depois, só a temática, o prazo e os textos. O prazo nunca vai para antes de agora, e
    a mudança é auditada (regra decidida 3 do ADR 0018)."""
    arquivos_novos: list[str] = []
    try:
        with transaction.atomic():
            contas.travar_conta(autor)
            atual = Atividade.objects.select_for_update().get(pk=atividade.pk)
            if not politicas.pode_editar_atividade(autor, atual):
                raise ErroDeRegra(
                    _("Só quem criou a atividade pode editá-la."), codigo="sem_permissao"
                )
            agora = timezone.now()
            tema = tema.strip()
            turmas = list(turmas)
            # Atividade antiga pode continuar sem temática.
            if categoria or atual.categoria:
                atual.categoria = _checar_categoria(categoria)
            if politicas.pode_mudar_turmas_e_inicio(atual, agora):
                if not tema:
                    raise ErroDeRegra(_("Escreva o tema da atividade."), codigo="tema_vazio")
                inicio_em = inicio_em or agora
                _checar_inicio_minimo(inicio_em, agora)
                _checar_datas(inicio_em, prazo_em, agora)
                turma_ids = _checar_turmas(autor, turmas)
                atual.tema, atual.inicio_em = tema, inicio_em
                AtividadeTurma.objects.filter(atividade=atual).exclude(
                    turma_id__in=turma_ids
                ).delete()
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
                    or {turma.pk for turma in turmas}
                    != set(atual.turmas.values_list("pk", flat=True))
                )
                if mudou:
                    raise ErroDeRegra(
                        _("A atividade já começou: o tema, o início e as turmas não mudam."),
                        codigo="atividade_iniciada",
                    )
                _checar_datas(atual.inicio_em, prazo_em, agora)
            _gravar_textos(autor, atual, textos, arquivos_novos)
            prazo_antigo = atual.prazo_em
            atual.prazo_em = prazo_em
            atual.save()
            if prazo_em != prazo_antigo:
                registrar_evento(TipoEvento.ATIVIDADE_PRAZO_ALTERADO, ator=autor, alvo=atual)
            return atual
    except BaseException:
        for nome in arquivos_novos:
            default_storage.delete(nome)
        raise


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
