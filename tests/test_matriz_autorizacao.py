"""Matriz de autorização (ADR 0016 e 0017): perfil x view -> código HTTP.

302 para o login quando anônimo; 403 para perfil sem permissão ou ação proibida;
404 para objeto fora do escopo `visiveis_para`. Toda rota dos módulos contas,
atividades, redacoes, correcao e denuncias tem de estar na matriz; o teste de
test_politicas.py confere as demais.
"""

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from escriba.atividades import servicos as atividades
from escriba.atividades.urls import urlpatterns as rotas_de_atividades
from escriba.contas.urls import urlpatterns as rotas_de_contas
from escriba.correcao import servicos as correcao
from escriba.correcao.urls import urlpatterns as rotas_de_correcao
from escriba.denuncias import abuso
from escriba.denuncias import servicos as denuncias
from escriba.denuncias.urls import urlpatterns as rotas_de_denuncias
from escriba.redacoes.urls import urlpatterns as rotas_de_redacoes

from . import pdfs
from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_redacao,
    criar_redacao_vencida,
    criar_texto,
    criar_turma,
    encerrar_prazo,
    tipo,
)
from .imagens import png

pytestmark = pytest.mark.django_db

PERFIS = [
    "anonimo",
    "aluno_sem_turma",
    "aluno_pendente",
    "aluno",
    "professor_pendente",
    "professor",
    "outro_professor",
    "administrador",
]


def _matriz(padrao: int, **excecoes: int) -> dict[str, int]:
    """Código esperado por perfil: anônimo vai para o login (302), os demais usam o
    padrão, salvo as exceções."""
    return {"anonimo": 302, **dict.fromkeys(PERFIS[1:], padrao), **excecoes}


SO_PROFESSOR = _matriz(403, professor=200, outro_professor=200)
DA_TURMA = _matriz(403, professor=200, outro_professor=404)
ACAO_NA_TURMA = _matriz(403, professor=302, outro_professor=404)
SO_ADMIN = _matriz(403, administrador=200)
ACAO_DO_ADMIN = _matriz(403, administrador=302)
DE_ALUNO = _matriz(403, aluno_sem_turma=200, aluno_pendente=200, aluno=200)
# Aluno sem turma aprovada não vê a atividade: 404.
ENVIO = _matriz(403, aluno_sem_turma=404, aluno_pendente=404, aluno=200)
GRAVAR_RASCUNHO = {**ENVIO, "aluno": 302}
DA_REDACAO = _matriz(
    403, aluno_sem_turma=404, aluno_pendente=404, aluno=200, professor=200, outro_professor=404
)
ANTES_DO_PRAZO = _matriz(403, outro_professor=404)

# Sem nota no recorte, a exportação volta para a tela (302).
EXPORTAR_TUDO = _matriz(403, professor=200, outro_professor=302)

# (nome da rota, argumentos a partir do cenário, método, códigos por perfil)
MATRIZ = [
    ("contas:termos", lambda c: [], "get", _matriz(200, anonimo=200)),
    ("contas:privacidade", lambda c: [], "get", _matriz(200, anonimo=200)),
    ("contas:seguranca_e_riscos", lambda c: [], "get", _matriz(200, anonimo=200)),
    ("contas:painel", lambda c: [], "get", _matriz(200)),
    # Exclusão: quem pode é mandado reautenticar (302); o administrador, não (403).
    ("contas:excluir_conta", lambda c: [], "get", _matriz(302, administrador=403)),
    ("contas:pedir_turma", lambda c: [], "get", DE_ALUNO),
    ("contas:turma_lista", lambda c: [], "get", SO_PROFESSOR),
    ("contas:turma_criar", lambda c: [], "get", SO_PROFESSOR),
    ("contas:turma_detalhe", lambda c: [c["turma"].pk], "get", DA_TURMA),
    ("contas:turma_editar", lambda c: [c["turma"].pk], "get", DA_TURMA),
    ("contas:turma_arquivar", lambda c: [c["turma"].pk], "get", DA_TURMA),
    ("contas:turma_excluir", lambda c: [c["turma"].pk], "get", DA_TURMA),
    (
        "contas:turma_aprovar_aluno",
        lambda c: [c["turma"].pk, c["aluno_pendente"].pk],
        "post",
        ACAO_NA_TURMA,
    ),
    (
        "contas:turma_recusar_aluno",
        lambda c: [c["turma"].pk, c["aluno_pendente"].pk],
        "post",
        ACAO_NA_TURMA,
    ),
    ("contas:turma_remover_aluno", lambda c: [c["turma"].pk, c["aluno"].pk], "post", ACAO_NA_TURMA),
    ("contas:professores_pendentes", lambda c: [], "get", SO_ADMIN),
    ("contas:professor_aprovar", lambda c: [c["professor_pendente"].pk], "post", ACAO_DO_ADMIN),
    ("contas:professor_recusar", lambda c: [c["professor_pendente"].pk], "post", ACAO_DO_ADMIN),
    ("contas:alunos", lambda c: [], "get", SO_ADMIN),
    ("contas:professor_lista", lambda c: [], "get", SO_ADMIN),
    ("contas:turmas_do_admin", lambda c: [], "get", SO_ADMIN),
    ("contas:conta_detalhe", lambda c: [c["aluno"].pk], "get", SO_ADMIN),
    ("contas:auditoria", lambda c: [], "get", SO_ADMIN),
    ("contas:situacao", lambda c: [], "get", SO_ADMIN),
    ("contas:campus_lista", lambda c: [], "get", SO_ADMIN),
    ("contas:campus_criar", lambda c: [], "get", SO_ADMIN),
    ("contas:campus_editar", lambda c: [c["turma"].campus_id], "get", SO_ADMIN),
    ("contas:conta_redefinir_mfa", lambda c: [c["professor"].pk], "get", ACAO_DO_ADMIN),
    ("contas:conta_verificar_email", lambda c: [c["professor"].pk], "get", ACAO_DO_ADMIN),
    ("contas:campus_excluir", lambda c: [c["turma"].campus_id], "get", SO_ADMIN),
    ("contas:aluno_turmas", lambda c: [c["aluno"].pk], "get", SO_ADMIN),
    (
        "contas:aluno_sair_da_turma",
        lambda c: [c["aluno"].pk, c["turma"].pk],
        "post",
        ACAO_DO_ADMIN,
    ),
    # atividades e textos motivadores
    ("atividades:texto_lista", lambda c: [], "get", SO_PROFESSOR),
    ("atividades:texto_criar", lambda c: [], "get", SO_PROFESSOR),
    ("atividades:texto_detalhe", lambda c: [c["texto_livre"].pk], "get", DA_TURMA),
    ("atividades:texto_editar", lambda c: [c["texto_livre"].pk], "get", DA_TURMA),
    ("atividades:texto_duplicar", lambda c: [c["texto_livre"].pk], "post", ACAO_NA_TURMA),
    ("atividades:texto_excluir", lambda c: [c["texto_livre"].pk], "get", DA_TURMA),
    # A imagem segue o escopo do texto: quem não o vê recebe 404.
    (
        "atividades:texto_imagem",
        lambda c: [c["texto"].pk],
        "get",
        _matriz(404, aluno=200, professor=200),
    ),
    ("atividades:atividade_lista", lambda c: [], "get", SO_PROFESSOR),
    ("atividades:atividade_criar", lambda c: [], "get", SO_PROFESSOR),
    (
        "atividades:atividade_detalhe",
        lambda c: [c["atividade"].pk],
        "get",
        _matriz(403, aluno=200, professor=200, outro_professor=404),
    ),
    ("atividades:atividade_editar", lambda c: [c["atividade"].pk], "get", DA_TURMA),
    # redações (aluno: envio e lista; professor: recebidas)
    ("redacoes:minhas_atividades", lambda c: [], "get", DE_ALUNO),
    ("redacoes:minhas_redacoes", lambda c: [], "get", DE_ALUNO),
    ("redacoes:enviar", lambda c: [c["atividade"].pk], "get", ENVIO),
    ("redacoes:rascunho", lambda c: [c["atividade"].pk], "post", GRAVAR_RASCUNHO),
    ("redacoes:descartar_rascunho", lambda c: [c["atividade"].pk], "post", GRAVAR_RASCUNHO),
    # reescrita (ADR 0051): só o autor de uma redação já corrigida
    ("redacoes:reescrever", lambda c: [c["corrigida"].pk], "get", ENVIO),
    ("redacoes:rascunho_reescrita", lambda c: [c["corrigida"].pk], "post", GRAVAR_RASCUNHO),
    (
        "redacoes:descartar_rascunho_reescrita",
        lambda c: [c["corrigida"].pk],
        "post",
        GRAVAR_RASCUNHO,
    ),
    ("correcao:comparar", lambda c: [c["reescrita"].pk], "get", DA_REDACAO),
    ("redacoes:lista", lambda c: [], "get", SO_PROFESSOR),
    # prazo por aluno (ADR 0058): o professor da turma do aluno
    ("redacoes:prazos", lambda c: [c["atividade"].pk], "get", DA_TURMA),
    (
        "redacoes:remover_prazo",
        lambda c: [c["atividade"].pk, c["aluno"].pk],
        "post",
        ACAO_NA_TURMA,
    ),
    # A redação segue o escopo: o autor e o professor da turma; o administrador, nunca.
    ("redacoes:detalhe", lambda c: [c["redacao"].pk], "get", DA_REDACAO),
    ("redacoes:pdf", lambda c: [c["redacao"].pk], "get", DA_REDACAO),
    # correção: só o professor da turma corrige; as ações voltam para a tela (302)
    ("correcao:corrigir", lambda c: [c["a_corrigir"].pk], "get", DA_TURMA),
    ("correcao:marcar", lambda c: [c["a_corrigir"].pk], "post", ACAO_NA_TURMA),
    (
        "correcao:excluir_marcador",
        lambda c: [c["corrigida"].pk, c["marcador"].pk],
        "post",
        ACAO_NA_TURMA,
    ),
    ("correcao:notas", lambda c: [c["a_corrigir"].pk], "post", ACAO_NA_TURMA),
    # RN10: antes do prazo, o professor da turma recebe 403 (a redação está no escopo).
    ("correcao:corrigir", lambda c: [c["redacao"].pk], "get", ANTES_DO_PRAZO),
    ("correcao:marcar", lambda c: [c["redacao"].pk], "post", ANTES_DO_PRAZO),
    ("correcao:notas", lambda c: [c["redacao"].pk], "post", ANTES_DO_PRAZO),
    ("correcao:reabrir", lambda c: [c["corrigida"].pk], "post", ACAO_NA_TURMA),
    # O resultado segue o escopo da redação; para o aluno, só a correção concluída.
    ("correcao:resultado", lambda c: [c["corrigida"].pk], "get", DA_REDACAO),
    ("correcao:resultado_pdf", lambda c: [c["corrigida"].pk], "get", DA_REDACAO),
    # painel de notas (ADR 0044): só o professor, e só das turmas dele
    ("correcao:notas_geral", lambda c: [], "get", SO_PROFESSOR),
    ("correcao:notas_turma", lambda c: [c["turma"].pk], "get", DA_TURMA),
    # planilha das notas (ADR 0056): o POST das mesmas rotas
    (
        "correcao:notas_geral",
        lambda c: [],
        "post",
        _matriz(403, professor=200, outro_professor=302),
    ),
    ("correcao:notas_turma", lambda c: [c["turma"].pk], "post", DA_TURMA),
    # evolução do aluno (ADR 0045): só aluno, com turma ou sem (as próprias correções)
    ("correcao:minha_evolucao", lambda c: [], "get", DE_ALUNO),
    # canal de denúncia (ADR 0020): formulário público; cada um vê as próprias denúncias,
    # e o administrador trata a fila
    ("denuncias:nova", lambda c: [], "get", _matriz(200, anonimo=200)),
    # descarte do cadastro pelo link do email (ADR 0068): público, vale pela assinatura
    ("contas:descartar_cadastro", lambda c: ["invalido"], "get", _matriz(200, anonimo=200)),
    ("denuncias:minhas", lambda c: [], "get", _matriz(200, administrador=403)),
    (
        "denuncias:detalhe",
        lambda c: [c["denuncia"].pk],
        "get",
        _matriz(404, aluno=200, administrador=200),
    ),
    ("denuncias:fila", lambda c: [], "get", SO_ADMIN),
    # uso abusivo do canal (ADR 0061): só o administrador
    ("denuncias:caso_abrir", lambda c: [c["denuncia"].pk], "get", SO_ADMIN),
    ("denuncias:casos", lambda c: [], "get", SO_ADMIN),
    ("denuncias:caso", lambda c: [c["caso"].pk], "get", SO_ADMIN),
    # Atendimento a pedidos de dados: o administrador é mandado reautenticar (302).
    ("denuncias:dados_busca", lambda c: [], "get", ACAO_DO_ADMIN),
    ("denuncias:dados_conta", lambda c: [c["denuncia"].autor_id], "get", ACAO_DO_ADMIN),
    ("denuncias:dados_corrigir", lambda c: [c["denuncia"].autor_id], "get", ACAO_DO_ADMIN),
    ("denuncias:dados_baixar", lambda c: [c["denuncia"].autor_id], "post", ACAO_DO_ADMIN),
    ("denuncias:tratar", lambda c: [c["denuncia"].pk], "post", ACAO_DO_ADMIN),
]

# Objetos fora do escopo, para perfis que teriam acesso à rota.
FORA_DO_ESCOPO = [
    # aluno de outra turma, pela turma do professor
    ("contas:turma_aprovar_aluno", lambda c: [c["turma"].pk, c["aluno_de_outra"].pk], "professor"),
    ("contas:turma_remover_aluno", lambda c: [c["turma"].pk, c["aluno_de_outra"].pk], "professor"),
    # turma que não existe
    ("contas:turma_detalhe", lambda c: [999_999], "professor"),
    # o alvo não é professor nem aluno, conforme a rota
    ("contas:professor_aprovar", lambda c: [c["aluno"].pk], "administrador"),
    ("contas:aluno_turmas", lambda c: [c["professor"].pk], "administrador"),
    ("contas:campus_editar", lambda c: [999_999], "administrador"),
    ("contas:campus_excluir", lambda c: [999_999], "administrador"),
    # atividade de outra turma, para o aluno; texto que não existe
    ("atividades:atividade_detalhe", lambda c: [c["atividade_de_outra"].pk], "aluno"),
    ("atividades:texto_detalhe", lambda c: [999_999], "professor"),
    # redação de colega, atividade de outra turma e redação que não existe
    ("redacoes:detalhe", lambda c: [c["redacao_de_colega"].pk], "aluno"),
    ("redacoes:pdf", lambda c: [c["redacao_de_colega"].pk], "aluno"),
    ("redacoes:enviar", lambda c: [c["atividade_de_outra"].pk], "aluno"),
    ("redacoes:detalhe", lambda c: [999_999], "professor"),
    # correção: redação inexistente, marcador de outra redação, resultado de colega e,
    # para o aluno, a correção ainda não concluída (RN14)
    ("correcao:corrigir", lambda c: [999_999], "professor"),
    ("correcao:excluir_marcador", lambda c: [c["a_corrigir"].pk, c["marcador"].pk], "professor"),
    ("correcao:resultado", lambda c: [c["redacao_de_colega"].pk], "aluno"),
    ("correcao:resultado", lambda c: [c["redacao"].pk], "aluno"),
    ("correcao:notas_turma", lambda c: [c["turma"].pk], "outro_professor"),
    ("correcao:notas_turma", lambda c: [999_999], "professor"),
    # denúncia de outra pessoa e denúncia que não existe
    ("denuncias:detalhe", lambda c: [c["denuncia_de_outro"].pk], "aluno"),
    ("denuncias:detalhe", lambda c: [999_999], "administrador"),
    ("denuncias:caso_abrir", lambda c: [999_999], "administrador"),
    ("denuncias:caso", lambda c: [999_999], "administrador"),
]


@pytest.fixture
def cenario(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    professor = criar_professor()
    outro_professor = criar_professor()
    turma = criar_turma(professor)
    outra_turma = criar_turma(outro_professor)
    texto = atividades.criar_texto(
        professor,
        titulo="Charge",
        imagem=SimpleUploadedFile("c.png", png()),
        imagem_descricao="Charge sobre o tema",
    )
    aluno = criar_aluno(turma)
    atividade = criar_atividade(professor, turmas=[turma], textos=[texto])
    nome_do_pdf = default_storage.save("redacoes/matriz.pdf", ContentFile(pdfs.simples()))
    corrigida = criar_redacao(
        aluno,
        criar_atividade(professor, turmas=[turma]),
        formato="pdf",
        pdf_nome=default_storage.save("redacoes/corrigida.pdf", ContentFile(pdfs.simples())),
        pdf_tamanho=1,
        pdf_paginas=1,
    )
    encerrar_prazo(corrigida.atividade)
    correcao.marcar_area(
        professor, corrigida, tipo=tipo(), pagina=1, x=0.1, y=0.1, largura=0.2, altura=0.1
    )
    correcao.salvar_notas(professor, corrigida, notas=dict.fromkeys(correcao.COMPETENCIAS, 120))
    concluida = correcao.concluir(professor, corrigida)
    administrador = criar_administrador()
    caso = abuso.abrir_caso(
        administrador,
        denuncias.registrar(None, tipo="violacao", texto="x", nome="N", email="n@exemplo.com"),
        criterio="ofensa",
        motivo="Ofensa.",
    )
    return {
        "caso": caso,
        "corrigida": corrigida,
        "reescrita": criar_redacao(aluno, corrigida.atividade, versao=2),
        "a_corrigir": criar_redacao_vencida(aluno),
        "marcador": concluida.marcadores.get(),
        "anonimo": None,
        "aluno_sem_turma": criar_aluno(),
        "aluno_pendente": criar_aluno(turma, aprovado=False),
        "aluno": aluno,
        "aluno_de_outra": criar_aluno(outra_turma),
        "professor_pendente": criar_professor(aprovado=False),
        "professor": professor,
        "outro_professor": outro_professor,
        "administrador": administrador,
        "turma": turma,
        "texto": texto,
        "texto_livre": criar_texto(professor),
        "atividade": atividade,
        "redacao": criar_redacao(
            aluno,
            atividade,
            formato="pdf",
            pdf_nome=nome_do_pdf,
            pdf_tamanho=1,
            pdf_paginas=1,
        ),
        "redacao_de_colega": criar_redacao(atividade=atividade),
        "atividade_de_outra": criar_atividade(outro_professor, turmas=[outra_turma]),
        "denuncia": denuncias.registrar(aluno, tipo="violacao", texto="Comentário ofensivo."),
        "denuncia_de_outro": denuncias.registrar(
            None, tipo="outro", texto="Dúvida.", nome="Responsável", email="r@exemplo.com"
        ),
    }


def _requisitar(client, entrar, cenario, perfil, rota, argumentos, metodo):
    if cenario[perfil] is not None:
        client = entrar(cenario[perfil])
    url = reverse(rota, args=argumentos(cenario))
    return getattr(client, metodo)(url)


@pytest.mark.parametrize("perfil", PERFIS)
@pytest.mark.parametrize(("rota", "argumentos", "metodo", "esperado"), MATRIZ, ids=lambda x: x)
def test_matriz(client, entrar, cenario, perfil, rota, argumentos, metodo, esperado):
    resposta = _requisitar(client, entrar, cenario, perfil, rota, argumentos, metodo)
    assert resposta.status_code == esperado[perfil]
    if perfil == "anonimo" and esperado[perfil] == 302:
        assert resposta["Location"].startswith(reverse("account_login"))


@pytest.mark.parametrize(("rota", "argumentos", "perfil"), FORA_DO_ESCOPO)
def test_objeto_fora_do_escopo_da_404(client, entrar, cenario, rota, argumentos, perfil):
    metodo = next(m for nome, _, m, _ in MATRIZ if nome == rota)
    resposta = _requisitar(client, entrar, cenario, perfil, rota, argumentos, metodo)
    assert resposta.status_code == 404


def test_acao_que_muda_estado_nao_aceita_get(entrar, cenario):
    cliente = entrar(cenario["professor"])
    url = reverse("contas:turma_aprovar_aluno", args=[cenario["turma"].pk, cenario["aluno"].pk])
    assert cliente.get(url).status_code == 405


def test_toda_rota_dos_modulos_esta_na_matriz():
    na_matriz = {rota for rota, *_ in MATRIZ}
    rotas = [
        ("contas", rotas_de_contas),
        ("atividades", rotas_de_atividades),
        ("redacoes", rotas_de_redacoes),
        ("correcao", rotas_de_correcao),
        ("denuncias", rotas_de_denuncias),
    ]
    todas = {f"{modulo}:{padrao.name}" for modulo, padroes in rotas for padrao in padroes}
    faltando = todas - na_matriz
    assert faltando == set(), f"Rotas sem linha na matriz de autorização: {sorted(faltando)}"
    assert all(set(esperado) == set(PERFIS) for *_, esperado in MATRIZ)
