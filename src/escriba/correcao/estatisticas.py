"""Estatísticas de notas para o painel do professor (ADR 0044).

Só leitura. Tudo parte de `Correcao.objects.visiveis_para(professor)`, então o
professor só enxerga as correções das turmas de que é o professor atual (RN12), e
só as concluídas entram nas notas: rascunho e "em correção" aparecem apenas nas
contagens de andamento. Só a primeira versão de cada redação conta: a reescrita
não muda médias nem andamento (ADR 0051). As contas são feitas em Python sobre as linhas já
filtradas, porque o volume de uma turma é pequeno e assim cada regra tem teste
próprio, sem depender de agregações do banco.
"""

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from itertools import pairwise
from statistics import mean, median

from django.db.models import Count
from django.utils import timezone

from escriba.redacoes import servicos as redacoes

from .formularios import NOMES_DAS_COMPETENCIAS
from .grade import DESCRICOES
from .models import COMPETENCIAS, Correcao

NOTA_MAXIMA = 1000
COMPETENCIA_MAXIMA = 200
# Faixas da nota final: de 200 em 200 pontos, os inteiros 0-200, 201-400 ... 801-1000.
FAIXAS = [(0, 200), (201, 400), (401, 600), (601, 800), (801, 1000)]

_CAMPOS = [
    "redacao__turma_id",
    "redacao__turma__nome",
    "redacao__turma__arquivada_em",
    "redacao__atividade_id",
    "redacao__atividade__tema",
    "redacao__atividade__prazo_em",
    "redacao__aluno_id",
    "redacao__aluno__nome",
    "redacao__aluno__matricula",
    "concluida_em",
    "nota_final",
    *COMPETENCIAS,
]


class Filtro:
    """Recorte pedido pelo professor: turmas, atividade e período de conclusão."""

    def __init__(
        self,
        *,
        turmas: list[int] | None = None,
        atividade: int | None = None,
        de: date | None = None,
        ate: date | None = None,
    ):
        self.turmas = turmas
        self.atividade = atividade
        self.de = de
        self.ate = ate

    def aplicar_a_redacoes(self, consulta):
        consulta = consulta.filter(versao=1)
        if self.turmas is not None:
            consulta = consulta.filter(turma_id__in=self.turmas)
        if self.atividade is not None:
            consulta = consulta.filter(atividade_id=self.atividade)
        return consulta

    def aplicar_a_correcoes(self, consulta):
        consulta = consulta.filter(redacao__versao=1)
        if self.turmas is not None:
            consulta = consulta.filter(redacao__turma_id__in=self.turmas)
        if self.atividade is not None:
            consulta = consulta.filter(redacao__atividade_id=self.atividade)
        fuso = timezone.get_current_timezone()
        if self.de is not None:
            consulta = consulta.filter(
                concluida_em__gte=timezone.make_aware(datetime.combine(self.de, time.min), fuso)
            )
        if self.ate is not None:
            # Até o fim do dia escolhido.
            consulta = consulta.filter(
                concluida_em__lt=timezone.make_aware(
                    datetime.combine(self.ate + timedelta(days=1), time.min), fuso
                )
            )
        return consulta


# ------------------------------------------------------------------ leitura
def linhas(professor, filtro: Filtro) -> list[dict]:
    """Correções concluídas que o professor vê, já no recorte, como dicionários simples."""
    consulta = Correcao.objects.visiveis_para(professor).filter(concluida_em__isnull=False)
    consulta = filtro.aplicar_a_correcoes(consulta)
    resultado = []
    for linha in consulta.values(*_CAMPOS).order_by("concluida_em", "pk"):
        resultado.append(
            {
                "turma_id": linha["redacao__turma_id"],
                "turma": linha["redacao__turma__nome"],
                "arquivada": linha["redacao__turma__arquivada_em"] is not None,
                "atividade_id": linha["redacao__atividade_id"],
                "tema": linha["redacao__atividade__tema"],
                "prazo_em": linha["redacao__atividade__prazo_em"],
                "aluno_id": linha["redacao__aluno_id"],
                "aluno": linha["redacao__aluno__nome"],
                "matricula": linha["redacao__aluno__matricula"],
                "concluida_em": linha["concluida_em"],
                "final": linha["nota_final"],
                "competencias": [linha[campo] for campo in COMPETENCIAS],
            }
        )
    return resultado


def atividades_do_professor(professor, turmas: list[int] | None = None) -> list[tuple[int, str]]:
    """Atividades com redação nas turmas do professor, para o filtro (mais recente antes)."""
    consulta = redacoes.redacoes_visiveis_para(professor)
    if turmas is not None:
        consulta = consulta.filter(turma_id__in=turmas)
    vistas = consulta.values_list("atividade_id", "atividade__tema", "atividade__prazo_em")
    unicas = {id_: (tema, prazo) for id_, tema, prazo in vistas}
    ordem = sorted(unicas.items(), key=lambda item: (item[1][1], item[0]), reverse=True)
    return [(id_, tema) for id_, (tema, _prazo) in ordem]


def andamento(professor, filtro: Filtro) -> dict:
    """Contagem de redações por situação, por turma e por atividade. Não depende do período:
    o que ainda não foi concluído não tem data de conclusão."""
    consulta = filtro.aplicar_a_redacoes(redacoes.redacoes_visiveis_para(professor))
    por_turma: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    por_atividade: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for item in consulta.values("turma_id", "atividade_id", "status").annotate(n=Count("pk")):
        por_turma[item["turma_id"]][item["status"]] += item["n"]
        por_atividade[item["atividade_id"]][item["status"]] += item["n"]
    return {"turmas": por_turma, "atividades": por_atividade}


# ------------------------------------------------------------------- contas
def _arredondar(valor: float) -> float:
    return round(valor + 1e-9, 1)


def resumo(notas: list[int]) -> dict | None:
    """Média, mediana, maior e menor da lista; `None` sem notas."""
    if not notas:
        return None
    return {
        "quantidade": len(notas),
        "media": _arredondar(mean(notas)),
        "mediana": _arredondar(median(notas)),
        "maior": max(notas),
        "menor": min(notas),
    }


def blocos(valor: float) -> list[bool]:
    """Os cinco blocos de 40 pontos de uma competência: preenche a partir da metade (ADR 0072)."""
    return [valor >= 40 * i - 20 for i in range(1, 6)]


def medias_por_competencia(itens: list[dict]) -> list[dict]:
    """Média de cada competência, com o rótulo e a mais fraca marcada."""
    if not itens:
        return []
    medias = [
        _arredondar(mean(item["competencias"][i] for item in itens))
        for i in range(len(COMPETENCIAS))
    ]
    # Com todas iguais não há "mais fraca" a destacar.
    menor = min(medias) if len(set(medias)) > 1 else None
    return [
        {
            "rotulo": rotulo,
            "numero": i + 1,
            "media": media,
            "percentual": _percentual(media, COMPETENCIA_MAXIMA),
            "mais_fraca": media == menor,
            "blocos": blocos(media),
        }
        for i, (rotulo, media) in enumerate(zip(NOMES_DAS_COMPETENCIAS, medias, strict=True))
    ]


def distribuicao(notas: list[int]) -> list[dict]:
    """Quantas notas finais caem em cada faixa de 200 pontos."""
    total = len(notas)
    resultado = []
    for inicio, fim in FAIXAS:
        quantidade = sum(inicio <= nota <= fim for nota in notas)
        resultado.append(
            {
                "inicio": inicio,
                "fim": fim,
                "quantidade": quantidade,
                "percentual": _percentual(quantidade, total) if total else 0,
            }
        )
    # A coluna mais cheia ocupa a altura toda do desenho; `topo` é o y do retângulo.
    maior = max(faixa["quantidade"] for faixa in resultado)
    for faixa in resultado:
        faixa["altura"] = _percentual(faixa["quantidade"], maior) if maior else 0
        faixa["topo"] = round(100 - faixa["altura"], 1)
    return resultado


def _percentual(valor: float, maximo: float) -> float:
    return round(100 * valor / maximo, 1) if maximo else 0


def linha_do_tempo(pontos: list[dict]) -> dict | None:
    """Posições do gráfico de linha (ADRs 0070 e 0072), em porcentagem da área: de 0 a 1000
    na altura, com os pontos igualmente espaçados na ordem recebida. Cada ponto traz `data`,
    `valor` e o que mais o template quiser mostrar. Os números da posição saem como texto
    para a tradução não trocar o ponto por vírgula no SVG. Nulo com menos de dois."""
    if len(pontos) < 2:
        return None

    def altura(valor: float) -> str:
        return f"{96 - 92 * valor / NOTA_MAXIMA:.2f}%"

    posicionados = [
        {**ponto, "x": f"{4 + 92 * i / (len(pontos) - 1):.2f}%", "y": altura(ponto["valor"])}
        for i, ponto in enumerate(pontos)
    ]
    media = _arredondar(mean(ponto["valor"] for ponto in pontos))
    return {
        "pontos": posicionados,
        "segmentos": [
            {"x1": a["x"], "y1": a["y"], "x2": b["x"], "y2": b["y"]}
            for a, b in pairwise(posicionados)
        ],
        "media": media,
        "altura_media": altura(media),
        "primeiro": posicionados[0],
        "ultimo": posicionados[-1],
    }


def por_atividade(itens: list[dict], situacao: dict) -> list[dict]:
    """Uma linha por atividade, da mais antiga para a mais nova (evolução da turma)."""
    grupos: dict[int, list[dict]] = defaultdict(list)
    for item in itens:
        grupos[item["atividade_id"]].append(item)
    resultado = []
    for atividade_id, grupo in grupos.items():
        notas = [item["final"] for item in grupo]
        contagem = situacao.get(atividade_id, {})
        resultado.append(
            {
                "id": atividade_id,
                "tema": grupo[0]["tema"],
                "prazo_em": grupo[0]["prazo_em"],
                "corrigidas": len(notas),
                "media": _arredondar(mean(notas)),
                "percentual": _percentual(mean(notas), NOTA_MAXIMA),
                "aguardando": contagem.get("aguardando", 0),
                "em_correcao": contagem.get("em_correcao", 0),
            }
        )
    resultado.sort(key=lambda linha: (linha["prazo_em"], linha["id"]))
    return resultado


def tendencia(notas: list[int]) -> str | None:
    """Compara a última nota com a anterior: subiu, caiu ou estável. Nula com menos de duas."""
    if len(notas) < 2:
        return None
    anterior, ultima = notas[-2], notas[-1]
    if ultima > anterior:
        return "subiu"
    if ultima < anterior:
        return "caiu"
    return "estavel"


def por_aluno(itens: list[dict], atividades: list[dict]) -> list[dict]:
    """Uma linha por aluno, com a nota em cada atividade (na ordem das colunas)."""
    ordem = [atividade["id"] for atividade in atividades]
    por_pessoa: dict[int, dict] = {}
    for item in itens:
        pessoa = por_pessoa.setdefault(
            item["aluno_id"], {"id": item["aluno_id"], "nome": item["aluno"], "notas": {}}
        )
        pessoa["notas"][item["atividade_id"]] = item["final"]
    resultado = []
    for pessoa in por_pessoa.values():
        na_ordem = [pessoa["notas"][id_] for id_ in ordem if id_ in pessoa["notas"]]
        resultado.append(
            {
                "id": pessoa["id"],
                "nome": pessoa["nome"],
                "colunas": [pessoa["notas"].get(id_) for id_ in ordem],
                # A mesma nota com o degrau do fundo (1 a 5), para a tabela em cores.
                "celulas": [
                    (nota, None if nota is None else min(5, nota // 200 + 1))
                    for nota in (pessoa["notas"].get(id_) for id_ in ordem)
                ],
                "quantidade": len(na_ordem),
                "media": _arredondar(mean(na_ordem)),
                "ultima": na_ordem[-1],
                "tendencia": tendencia(na_ordem),
            }
        )
    resultado.sort(key=lambda linha: (linha["nome"].casefold(), linha["id"]))
    return resultado


def por_turma(turmas, itens: list[dict], situacao: dict) -> list[dict]:
    """Uma linha por turma do professor, mesmo sem correção concluída."""
    grupos: dict[int, list[int]] = defaultdict(list)
    for item in itens:
        grupos[item["turma_id"]].append(item["final"])
    resultado = []
    for turma in turmas:
        notas = grupos.get(turma.pk, [])
        contagem = situacao.get(turma.pk, {})
        resultado.append(
            {
                "id": turma.pk,
                "nome": turma.nome,
                "arquivada": turma.arquivada_em is not None,
                "corrigidas": len(notas),
                "media": _arredondar(mean(notas)) if notas else None,
                "percentual": _percentual(mean(notas), NOTA_MAXIMA) if notas else 0,
                "aguardando": contagem.get("aguardando", 0),
                "em_correcao": contagem.get("em_correcao", 0),
            }
        )
    return resultado


def painel(professor, filtro: Filtro, turmas) -> dict:
    """Tudo o que as telas mostram, para as turmas já escolhidas em `filtro`."""
    itens = linhas(professor, filtro)
    situacao = andamento(professor, filtro)
    notas = [item["final"] for item in itens]
    atividades = por_atividade(itens, situacao["atividades"])
    return {
        "resumo": resumo(notas),
        "competencias": medias_por_competencia(itens),
        "distribuicao": distribuicao(notas),
        "atividades": atividades,
        "grafico": linha_do_tempo(
            [{**a, "data": a["prazo_em"], "valor": a["media"]} for a in atividades]
        ),
        "a_corrigir": sum(
            contagem.get("aguardando", 0) + contagem.get("em_correcao", 0)
            for contagem in situacao["turmas"].values()
        ),
        "alunos": por_aluno(itens, atividades),
        "turmas": por_turma(turmas, itens, situacao["turmas"]),
        "sem_dados": not itens,
    }


# ------------------------------------------------------------ evolução do aluno
def _linhas_do_aluno(aluno) -> list[dict]:
    """Correções concluídas das redações do próprio aluno, da atividade mais antiga para a
    mais nova (pelo prazo). `visiveis_para` já limita o aluno às próprias redações."""
    consulta = Correcao.objects.visiveis_para(aluno).filter(
        concluida_em__isnull=False, redacao__versao=1
    )
    campos = [
        "redacao_id",
        "redacao__atividade__tema",
        "redacao__atividade__prazo_em",
        "concluida_em",
        "nota_final",
        *COMPETENCIAS,
    ]
    itens = [
        {
            "redacao_id": linha["redacao_id"],
            "tema": linha["redacao__atividade__tema"],
            "prazo_em": linha["redacao__atividade__prazo_em"],
            "concluida_em": linha["concluida_em"],
            "final": linha["nota_final"],
            "competencias": [linha[campo] for campo in COMPETENCIAS],
        }
        for linha in consulta.values(*campos)
    ]
    itens.sort(key=lambda item: (item["prazo_em"], item["redacao_id"]))
    return itens


def _sinal(variacao: int | None) -> str | None:
    if variacao is None:
        return None
    return "subiu" if variacao > 0 else "caiu" if variacao < 0 else "estavel"


def evolucao_do_aluno(aluno) -> dict:
    """Painel do próprio aluno: a nota de cada redação corrigida, a variação entre elas e a
    média de cada competência (com a primeira e a última nota, para ver o que melhorou).
    Só dados dele; não há comparação com a turma, para ninguém ver nota de colega."""
    itens = _linhas_do_aluno(aluno)
    if not itens:
        return {"sem_dados": True}
    notas = [item["final"] for item in itens]
    redacoes_ = []
    for posicao, item in enumerate(itens):
        variacao = item["final"] - notas[posicao - 1] if posicao else None
        redacoes_.append(
            {
                **item,
                "percentual": _percentual(item["final"], NOTA_MAXIMA),
                "variacao": variacao,
                "sinal": _sinal(variacao),
            }
        )
    primeira, ultima = itens[0], itens[-1]
    competencias = medias_por_competencia(itens)
    for i, competencia in enumerate(competencias):
        competencia["primeira"] = primeira["competencias"][i]
        competencia["ultima"] = ultima["competencias"][i]
        competencia["variacao"] = ultima["competencias"][i] - primeira["competencias"][i]
        competencia["sinal"] = _sinal(competencia["variacao"] if len(itens) > 1 else None)
    return {
        "sem_dados": False,
        "resumo": {
            **resumo(notas),
            "ultima": notas[-1],
            "primeira": notas[0],
            "variacao_total": notas[-1] - notas[0] if len(notas) > 1 else None,
            "sinal_total": _sinal(notas[-1] - notas[0]) if len(notas) > 1 else None,
            "tendencia": tendencia(notas),
        },
        "redacoes": redacoes_,
        "grafico": linha_do_tempo(
            [{**item, "data": item["prazo_em"], "valor": item["final"]} for item in itens]
        ),
        "competencias": competencias,
        "mais_fraca_agora": _mais_fraca(ultima["competencias"]),
        "uma_so": len(itens) == 1,
    }


def _mais_fraca(notas: list[int]) -> dict | None:
    """Competência de menor nota na última correção; nula se todas forem iguais."""
    if len(set(notas)) == 1:
        return None
    i = notas.index(min(notas))
    # O texto do próximo nível da grade (ADR 0054) diz o que treinar.
    proximo = notas[i] + 40
    return {
        "numero": i + 1,
        "rotulo": NOMES_DAS_COMPETENCIAS[i],
        "nota": notas[i],
        "proximo": proximo,
        "texto_do_proximo": DESCRICOES[i][proximo],
    }


def variacao_desde_a_anterior(aluno, redacao_id: int) -> int | None:
    """Quanto a nota desta redação mudou em relação à anterior do próprio aluno, na mesma
    ordem da evolução. Nula para a primeira e para quem não entra na evolução (reescrita)."""
    itens = _linhas_do_aluno(aluno)
    for anterior, atual in pairwise(itens):
        if atual["redacao_id"] == redacao_id:
            return atual["final"] - anterior["final"]
    return None
