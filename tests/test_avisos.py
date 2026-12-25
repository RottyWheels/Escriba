"""Avisos do sininho (ADR 0047): serviço, telas, eventos que geram avisos e retenção."""

import re
from datetime import timedelta
from io import StringIO

import pytest
from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from escriba.atividades import servicos as atividades
from escriba.contas import servicos as contas
from escriba.correcao import servicos as correcao
from escriba.nucleo import servicos
from escriba.nucleo.models import Aviso, TipoAviso
from escriba.redacoes import servicos as redacoes

from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_redacao_vencida,
    criar_turma,
    encerrar_prazo,
)
from .test_autenticacao import _cadastro

pytestmark = pytest.mark.django_db

NOTAS = {f"nota_c{n}": 160 for n in range(1, 6)}


def _tipos(usuario):
    return list(
        Aviso.objects.filter(usuario_id=usuario.pk).order_by("id").values_list("tipo", flat=True)
    )


# --------------------------------------------------------------- serviço
def test_avisar_cria_um_aviso_por_pessoa_e_aceita_modelo_ou_id():
    a, b = criar_aluno(), criar_aluno()
    servicos.avisar([a, b.pk, a], TipoAviso.ENTRADA_APROVADA, "Oi", url="/painel/")
    assert Aviso.objects.count() == 2
    assert servicos.contar_avisos_novos(a) == 1


def test_avisar_recusa_endereco_de_fora_do_site():
    aluno = criar_aluno()
    for url in ("https://exemplo.com/", "//exemplo.com/", "painel/"):
        with pytest.raises(ValueError, match="caminho do próprio site"):
            servicos.avisar([aluno], TipoAviso.ENTRADA_APROVADA, "Oi", url=url)


def test_chave_evita_avisar_duas_vezes():
    aluno = criar_aluno()
    for _ in range(2):
        servicos.avisar([aluno], TipoAviso.PRAZO_ENCERRADO, "Oi", chave="x")
    servicos.avisar([aluno], TipoAviso.PRAZO_ENCERRADO, "Oi", chave="y")
    assert Aviso.objects.filter(usuario_id=aluno.pk).count() == 2


def test_texto_longo_e_cortado_em_200():
    aluno = criar_aluno()
    servicos.avisar([aluno], TipoAviso.ENTRADA_APROVADA, "a" * 500)
    assert len(Aviso.objects.get().texto) == 200


def test_marcar_como_lido_so_vale_para_os_proprios_avisos():
    dono, outro = criar_aluno(), criar_aluno()
    servicos.avisar([dono], TipoAviso.ENTRADA_APROVADA, "Oi")
    aviso = Aviso.objects.get()
    assert servicos.marcar_aviso_lido(outro, aviso.pk) is False
    assert servicos.contar_avisos_novos(dono) == 1
    assert servicos.marcar_aviso_lido(dono, aviso.pk) is True
    assert servicos.marcar_aviso_lido(dono, aviso.pk) is True  # repetir não é erro
    assert servicos.contar_avisos_novos(dono) == 0


def test_marcar_todos_como_lidos():
    aluno = criar_aluno()
    servicos.avisar([aluno], TipoAviso.ENTRADA_APROVADA, "1")
    servicos.avisar([aluno], TipoAviso.ENTRADA_RECUSADA, "2")
    assert servicos.marcar_avisos_lidos(aluno) == 2
    assert servicos.contar_avisos_novos(aluno) == 0


# ----------------------------------------------------------------- telas
def test_lista_mostra_so_os_avisos_da_pessoa_e_o_numero_no_cabecalho(entrar):
    aluno, outro = criar_aluno(), criar_aluno()
    servicos.avisar([aluno], TipoAviso.ENTRADA_APROVADA, "Aviso do aluno", url="/painel/")
    servicos.avisar([outro], TipoAviso.ENTRADA_APROVADA, "Aviso de outro")
    resposta = entrar(aluno).get(reverse("nucleo:avisos"))
    html = resposta.content.decode()
    assert "Aviso do aluno" in html
    assert "Aviso de outro" not in html
    assert '1<span class="sr-only"> novos</span>' in html


def test_lista_vazia(entrar):
    resposta = entrar(criar_aluno()).get(reverse("nucleo:avisos"))
    assert "Você não tem avisos." in resposta.content.decode()


def test_marcar_pela_tela_exige_post_e_nao_mexe_em_aviso_alheio(entrar):
    aluno, outro = criar_aluno(), criar_aluno()
    servicos.avisar([outro], TipoAviso.ENTRADA_APROVADA, "De outro")
    alheio = Aviso.objects.get()
    cliente = entrar(aluno)
    assert cliente.get(reverse("nucleo:aviso_lido", args=[alheio.pk])).status_code == 405
    assert cliente.post(reverse("nucleo:aviso_lido", args=[alheio.pk])).status_code == 404
    alheio.refresh_from_db()
    assert alheio.lido_em is None


def test_marcar_pela_tela(entrar):
    aluno = criar_aluno()
    servicos.avisar([aluno], TipoAviso.ENTRADA_APROVADA, "Um")
    servicos.avisar([aluno], TipoAviso.ENTRADA_APROVADA, "Dois")
    cliente = entrar(aluno)
    primeiro = Aviso.objects.order_by("id").first()
    assert cliente.post(reverse("nucleo:aviso_lido", args=[primeiro.pk])).status_code == 302
    assert servicos.contar_avisos_novos(aluno) == 1
    assert cliente.post(reverse("nucleo:avisos_lidos")).status_code == 302
    assert servicos.contar_avisos_novos(aluno) == 0


def test_anonimo_vai_para_o_login(client):
    resposta = client.get(reverse("nucleo:avisos"))
    assert resposta.status_code == 302
    assert "login" in resposta["Location"]


def test_formularios_exigem_csrf(client_csrf):
    aluno = criar_aluno()
    client_csrf.force_login(aluno)
    assert client_csrf.post(reverse("nucleo:avisos_lidos")).status_code == 403


# ---------------------------------------------------------------- eventos
def test_pedido_de_entrada_avisa_o_professor_da_turma():
    turma = criar_turma()
    contas.pedir_entrada(criar_aluno(), turma.codigo)
    assert _tipos(turma.professor) == ["entrada_pedida"]


def test_aprovar_e_recusar_entrada_avisam_o_aluno():
    turma = criar_turma()
    aprovado, recusado = criar_aluno(), criar_aluno()
    for aluno in (aprovado, recusado):
        contas.pedir_entrada(aluno, turma.codigo)
    contas.aprovar_entrada(turma.professor, turma, aprovado)
    contas.recusar_entrada(turma.professor, turma, recusado)
    assert _tipos(aprovado) == ["entrada_aprovada"]
    assert _tipos(recusado) == ["entrada_recusada"]


def test_professor_novo_avisa_os_administradores_ativos_uma_vez():
    admin, inativo = criar_administrador(), criar_administrador(is_active=False)
    professor = criar_professor(aprovado=False)
    contas.avisar_professor_pendente(professor)
    contas.avisar_professor_pendente(professor)
    assert _tipos(admin) == ["professor_pendente"]
    assert _tipos(inativo) == []


def test_cadastro_de_professor_avisa_o_administrador(client):
    admin = criar_administrador()
    client.post(reverse("account_signup"), _cadastro(perfil="professor", declara_idade=None))
    assert _tipos(admin) == []  # só depois de confirmar o email (ADR 0069)
    link = re.search(r"/contas/confirm-email/[^/]+/", mail.outbox[0].body).group()
    client.post(link)
    assert _tipos(admin) == ["professor_pendente"]


def test_cadastro_de_aluno_nao_avisa_o_administrador(client):
    admin = criar_administrador()
    client.post(reverse("account_signup"), _cadastro())
    assert _tipos(admin) == []


def test_primeiro_envio_avisa_o_professor_mas_a_edicao_nao():
    redacao_pronta = criar_redacao_vencida()
    atividade = criar_atividade(redacao_pronta.turma.professor, turmas=[redacao_pronta.turma])
    aluno = criar_aluno(redacao_pronta.turma)
    redacoes.enviar(aluno, atividade, texto="Primeira versão " * 10)
    redacoes.enviar(aluno, atividade, texto="Segunda versão " * 10)
    avisos = Aviso.objects.filter(usuario_id=atividade.autor_id, tipo="redacao_enviada")
    assert avisos.count() == 1
    assert atividade.tema in avisos.get().texto
    assert aluno.nome not in avisos.get().texto


def test_concluir_e_reabrir_avisam_o_aluno():
    redacao = criar_redacao_vencida()
    professor = redacao.turma.professor
    correcao.salvar_notas(professor, redacao, notas=NOTAS)
    correcao.concluir(professor, redacao)
    correcao.reabrir(professor, redacao)
    assert _tipos(redacao.aluno) == ["correcao_concluida", "correcao_reaberta"]


def test_prazo_encerrado_avisa_o_autor_uma_vez_so():
    atividade = criar_atividade()
    ainda_aberta = criar_atividade(atividade.autor)
    assert atividades.avisar_prazos_encerrados() == 0
    encerrar_prazo(atividade)
    assert atividades.avisar_prazos_encerrados() == 1
    saida = StringIO()
    call_command("avisar_prazos", stdout=saida)
    assert "atividade(s) verificadas" in saida.getvalue()
    assert Aviso.objects.filter(usuario_id=atividade.autor_id, tipo="prazo_encerrado").count() == 1
    assert ainda_aberta.prazo_em > timezone.now()


def test_prazo_encerrado_ha_mais_de_uma_semana_nao_avisa():
    atividade = criar_atividade(inicio_em=timezone.now() - timedelta(days=20))
    atividade.prazo_em = timezone.now() - timedelta(days=10)
    atividade.save()
    assert atividades.avisar_prazos_encerrados() == 0
    assert not Aviso.objects.exists()


# ------------------------------------------------------ retenção e exclusão
def test_expurgo_apaga_lidos_com_30_dias_e_demais_com_90():
    aluno = criar_aluno()
    for texto in ("lido velho", "lido novo", "velho", "novo"):
        servicos.avisar([aluno], TipoAviso.ENTRADA_APROVADA, texto)
    agora = timezone.now()
    Aviso.objects.filter(texto="lido velho").update(lido_em=agora - timedelta(days=31))
    Aviso.objects.filter(texto="lido novo").update(lido_em=agora - timedelta(days=29))
    Aviso.objects.filter(texto="velho").update(criado_em=agora - timedelta(days=91))
    assert servicos.expurgar_avisos(simular=True) == 2
    assert Aviso.objects.count() == 4
    assert servicos.expurgar_avisos() == 2
    assert sorted(Aviso.objects.values_list("texto", flat=True)) == ["lido novo", "novo"]


def test_comando_expurgar_avisos():
    saida = StringIO()
    call_command("expurgar_avisos", "--dry-run", stdout=saida)
    assert "0 aviso(s) seriam apagados" in saida.getvalue()
    call_command("expurgar_avisos", stdout=saida)
    assert "0 aviso(s) apagados" in saida.getvalue()


def test_excluir_a_conta_apaga_os_avisos():
    aluno, outro = criar_aluno(), criar_aluno()
    servicos.avisar([aluno, outro], TipoAviso.ENTRADA_APROVADA, "Oi")
    contas.excluir_conta(aluno)
    assert list(Aviso.objects.values_list("usuario_id", flat=True)) == [outro.pk]


def test_avisos_entram_no_pacote_de_dados():
    aluno = criar_aluno()
    servicos.avisar([aluno], TipoAviso.ENTRADA_APROVADA, "Oi")
    dados = servicos.dados_dos_avisos(aluno.pk)
    assert [d["texto"] for d in dados] == ["Oi"]
    assert dados[0]["lido_em"] is None
