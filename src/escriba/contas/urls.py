from django.urls import path

from . import views

app_name = "contas"

urlpatterns = [
    path("termos/", views.termos, name="termos"),
    path("privacidade/", views.privacidade, name="privacidade"),
    path("seguranca-e-riscos/", views.seguranca_e_riscos, name="seguranca_e_riscos"),
    path(
        "cadastro/descartar/<str:token>/",
        views.DescartarCadastroView.as_view(),
        name="descartar_cadastro",
    ),
    path("painel/", views.PainelView.as_view(), name="painel"),
    path("conta/excluir/", views.ExcluirContaView.as_view(), name="excluir_conta"),
    # aluno
    path("turma/entrar/", views.PedirTurmaView.as_view(), name="pedir_turma"),
    # professor
    path("turmas/", views.TurmaListaView.as_view(), name="turma_lista"),
    path("turmas/nova/", views.TurmaCriarView.as_view(), name="turma_criar"),
    path("turmas/<int:pk>/", views.TurmaDetalheView.as_view(), name="turma_detalhe"),
    path("turmas/<int:pk>/editar/", views.TurmaEditarView.as_view(), name="turma_editar"),
    path(
        "turmas/<int:pk>/arquivar/",
        views.TurmaAcaoView.as_view(acao="arquivar"),
        name="turma_arquivar",
    ),
    path(
        "turmas/<int:pk>/excluir/",
        views.TurmaAcaoView.as_view(acao="excluir"),
        name="turma_excluir",
    ),
    path(
        "turmas/<int:pk>/alunos/<int:aluno_pk>/aprovar/",
        views.DecisaoDeEntradaView.as_view(acao="aprovar"),
        name="turma_aprovar_aluno",
    ),
    path(
        "turmas/<int:pk>/alunos/<int:aluno_pk>/recusar/",
        views.DecisaoDeEntradaView.as_view(acao="recusar"),
        name="turma_recusar_aluno",
    ),
    path(
        "turmas/<int:pk>/alunos/<int:aluno_pk>/remover/",
        views.DecisaoDeEntradaView.as_view(acao="remover"),
        name="turma_remover_aluno",
    ),
    # administrador
    path(
        "administracao/professores/",
        views.ProfessoresPendentesView.as_view(),
        name="professores_pendentes",
    ),
    path(
        "administracao/professores/<int:pk>/aprovar/",
        views.DecisaoDeProfessorView.as_view(acao="aprovar"),
        name="professor_aprovar",
    ),
    path(
        "administracao/professores/<int:pk>/recusar/",
        views.DecisaoDeProfessorView.as_view(acao="recusar"),
        name="professor_recusar",
    ),
    path(
        "administracao/professores/todos/",
        views.ProfessoresView.as_view(),
        name="professor_lista",
    ),
    path("administracao/turmas/", views.TurmasDoAdminView.as_view(), name="turmas_do_admin"),
    path("administracao/contas/<int:pk>/", views.ContaView.as_view(), name="conta_detalhe"),
    path(
        "administracao/contas/<int:pk>/redefinir-mfa/",
        views.RedefinirMFAView.as_view(),
        name="conta_redefinir_mfa",
    ),
    path(
        "administracao/contas/<int:pk>/verificar-email/",
        views.VerificarEmailView.as_view(),
        name="conta_verificar_email",
    ),
    path("administracao/situacao/", views.SituacaoView.as_view(), name="situacao"),
    path("administracao/auditoria/", views.AuditoriaView.as_view(), name="auditoria"),
    path("administracao/campus/", views.CampusListaView.as_view(), name="campus_lista"),
    path("administracao/campus/novo/", views.CampusCriarView.as_view(), name="campus_criar"),
    path(
        "administracao/campus/<int:pk>/editar/",
        views.CampusEditarView.as_view(),
        name="campus_editar",
    ),
    path(
        "administracao/campus/<int:pk>/excluir/",
        views.CampusExcluirView.as_view(),
        name="campus_excluir",
    ),
    path("administracao/alunos/", views.AlunosView.as_view(), name="alunos"),
    path(
        "administracao/alunos/<int:pk>/turmas/",
        views.TurmasDoAlunoView.as_view(),
        name="aluno_turmas",
    ),
    path(
        "administracao/alunos/<int:pk>/turmas/<int:turma_pk>/remover/",
        views.RetirarDaTurmaView.as_view(),
        name="aluno_sair_da_turma",
    ),
]
