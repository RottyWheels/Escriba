"""RN10: a correção só começa depois do prazo da atividade (decisão do Edwu, 2026-12-13).

Antes do prazo, o professor da turma vê a redação, mas a tela de correção e as ações
respondem 403 com a explicação; o aluno continua editando. A correção já começada
continua se o prazo for estendido: o texto segue congelado (RS02).
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from escriba.atividades.models import Atividade
from escriba.correcao import servicos
from escriba.correcao.models import Correcao
from escriba.redacoes import politicas
from escriba.redacoes import servicos as redacoes
from escriba.redacoes.models import Status

from .fabricas import (
    criar_professor,
    criar_redacao,
    criar_redacao_vencida,
    encerrar_prazo,
    tipo,
)

pytestmark = pytest.mark.django_db
NOTAS = {f"nota_c{i}": 160 for i in range(1, 6)}


def _estender_prazo(atividade, dias=3):
    Atividade.objects.filter(pk=atividade.pk).update(prazo_em=timezone.now() + timedelta(days=dias))
    atividade.refresh_from_db()


def test_limite_exato_do_prazo():
    redacao = criar_redacao()
    professor = redacao.turma.professor
    prazo = redacao.atividade.prazo_em
    um_instante = timedelta(microseconds=1)
    assert not politicas.pode_corrigir(professor, redacao, prazo - um_instante)
    assert politicas.pode_corrigir(professor, redacao, prazo)
    assert politicas.pode_corrigir(professor, redacao, prazo + um_instante)
    # O aluno envia até o instante anterior ao prazo (RN05), sem sobreposição.
    assert politicas.atividade_aberta(redacao.atividade, prazo - um_instante)
    assert not politicas.atividade_aberta(redacao.atividade, prazo)


def test_antes_do_prazo_o_servico_recusa_e_nada_congela():
    redacao = criar_redacao()
    professor = redacao.turma.professor
    acoes = [
        lambda: servicos.marcar_trecho(professor, redacao, tipo=tipo(), inicio=0, fim=5),
        lambda: servicos.salvar_notas(professor, redacao, notas=NOTAS),
        lambda: servicos.concluir(professor, redacao),
    ]
    for acao in acoes:
        with pytest.raises(servicos.ErroDeRegra, match="depois do prazo da atividade"):
            acao()
    redacao.refresh_from_db()
    assert redacao.status == Status.AGUARDANDO
    assert not Correcao.objects.exists()
    # O aluno continua editando até o fim do prazo.
    redacoes.enviar(redacao.aluno, redacao.atividade, texto="Texto revisto")


@pytest.mark.parametrize(
    ("rota", "metodo"),
    [
        ("correcao:corrigir", "get"),
        ("correcao:marcar", "post"),
        ("correcao:notas", "post"),
    ],
)
def test_antes_do_prazo_a_tela_e_as_acoes_dao_403_com_explicacao(entrar, rota, metodo):
    redacao = criar_redacao()
    cliente = entrar(redacao.turma.professor)
    resposta = getattr(cliente, metodo)(reverse(rota, args=[redacao.pk]))
    assert resposta.status_code == 403
    assert "A correção fica disponível depois do prazo da atividade" in resposta.content.decode()
    assert not Correcao.objects.exists()


def test_antes_do_prazo_o_professor_ve_a_redacao_sem_o_botao(entrar):
    redacao = criar_redacao()
    html = entrar(redacao.turma.professor).get(reverse("redacoes:detalhe", args=[redacao.pk]))
    html = html.content.decode()
    assert "Correção disponível após o prazo" in html
    assert reverse("correcao:corrigir", args=[redacao.pk]) not in html
    assert redacao.texto in html


def test_depois_do_prazo_o_botao_aparece(entrar):
    redacao = criar_redacao_vencida()
    html = entrar(redacao.turma.professor).get(reverse("redacoes:detalhe", args=[redacao.pk]))
    html = html.content.decode()
    assert "Corrigir redação" in html
    assert "Correção disponível após o prazo" not in html


def test_prazo_estendido_depois_de_iniciada_a_correcao():
    """A correção começada continua; o texto segue congelado e o aluno não edita."""
    redacao = criar_redacao_vencida()
    professor = redacao.turma.professor
    servicos.marcar_trecho(professor, redacao, tipo=tipo(), inicio=0, fim=5)
    _estender_prazo(redacao.atividade)
    redacao.refresh_from_db()
    servicos.salvar_notas(professor, redacao, notas=NOTAS)
    servicos.concluir(professor, redacao)
    servicos.reabrir(professor, redacao)
    with pytest.raises(redacoes.ErroDeRegra):
        redacoes.enviar(redacao.aluno, redacao.atividade, texto="Troca")


def test_prazo_estendido_antes_de_iniciar_volta_a_esperar():
    """Sem correção começada, o prazo estendido vale de novo: o aluno edita e o
    professor espera o novo prazo."""
    redacao = criar_redacao_vencida()
    _estender_prazo(redacao.atividade)
    with pytest.raises(servicos.ErroDeRegra, match="depois do prazo"):
        servicos.marcar_trecho(redacao.turma.professor, redacao, tipo=tipo(), inicio=0, fim=5)
    redacoes.enviar(redacao.aluno, redacao.atividade, texto="Texto revisto")
    encerrar_prazo(redacao.atividade)
    redacao.refresh_from_db()
    servicos.marcar_trecho(redacao.turma.professor, redacao, tipo=tipo(), inicio=0, fim=5)


def test_outro_professor_continua_sem_acesso():
    redacao = criar_redacao()
    with pytest.raises(servicos.ErroDeRegra, match="Só o professor da turma"):
        servicos.marcar_trecho(criar_professor(), redacao, tipo=tipo(), inicio=0, fim=5)
