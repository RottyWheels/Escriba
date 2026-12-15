"""Dados de exemplo para testar à mão no ambiente de desenvolvimento.

    docker compose exec web python manage.py popular_dev \
        --professor prof@teste.local --turma 1814

Cria alunos aprovados na turma, três textos motivadores, uma atividade em andamento e
uma redação de cada aluno. Passa pelos serviços dos módulos, então as regras e a
auditoria valem como na tela. Pode rodar de novo: o que já existe é mantido. Só roda
com DEBUG ligado. Fica em `redacoes`, o módulo mais alto de que precisa (ADR 0011).
"""

from datetime import timedelta

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from escriba.atividades import servicos as atividades
from escriba.contas import servicos as contas
from escriba.redacoes import servicos as redacoes
from escriba.redacoes.models import Redacao

# Senha de mentira, só para as contas de exemplo do banco de desenvolvimento.
SENHA_DE_TESTE = "redacao-de-teste-2026"
DOMINIO = "teste.local"
DIAS_DE_PRAZO = 7

TEMA = "Desafios da inclusão digital nas escolas públicas brasileiras"

TEXTOS_MOTIVADORES = [
    (
        "Texto I: conectar não é o mesmo que incluir",
        "Levar internet até a escola é só o primeiro passo. Uma rede lenta, que funciona "
        "apenas na secretaria, não muda a aula. A inclusão digital acontece quando "
        "estudantes e professores têm equipamento, conexão e tempo para aprender a usar "
        "as ferramentas para pesquisar, produzir e avaliar informação.",
    ),
    (
        "Texto II: uma sala, um celular",
        "Na casa de muitos estudantes, um único celular é dividido entre irmãos e pais, "
        "com um pacote de dados que acaba antes do fim do mês. Quando a tarefa é enviada "
        "por aplicativo, quem não consegue abrir o arquivo fica para trás, mesmo tendo "
        "vontade de estudar.",
    ),
    (
        "Texto III: o que diz a Constituição",
        "O artigo 205 da Constituição Federal de 1988 define a educação como direito de "
        "todos e dever do Estado e da família. O artigo 206 estabelece, entre os "
        "princípios do ensino, a igualdade de condições para o acesso e a permanência na "
        "escola.",
    ),
]

# (nome, redação). Há erros de propósito, para ter o que marcar na correção.
ALUNOS = [
    (
        "Ana Beatriz Souza",
        "A Constituição de 1988 garante a educação como direito de todos. Na prática, "
        "porém, a falta de acesso à tecnologia impede que muitos estudantes exerçam esse "
        "direito em condições iguais. Isso ocorre pela infraestrutura precária das escolas "
        "e pela desigualdade de renda das famílias.\n\n"
        "Em primeiro lugar, muitas escolas públicas não têm laboratório funcionando. Os "
        "computadores são antigos e a internet não chega às salas. Assim, o professor "
        "planeja uma aula que não consegue realizar.\n\n"
        "Além disso, fora da escola a situação se repete. Quando a família divide um único "
        "celular, o estudo disputa espaço com o trabalho dos pais.\n\n"
        "Portanto, cabe ao Ministério da Educação, em parceria com os municípios, equipar "
        "as escolas e abrir os laboratórios no contraturno, por meio de um plano com metas "
        "anuais, a fim de que nenhum aluno dependa apenas do próprio bolso para aprender.",
    ),
    (
        "Bruno Oliveira Lima",
        "Hoje em dia a tecnologia esta em todo lugar, mais nem todo mundo tem acesso a "
        "ela. Nas escolas publicas isso é um problema muito grande.\n\n"
        "Muitas escola não possue internet boa. Os alunos querem pesquisar e não "
        "consegue. A internet é importante, a internet ajuda nos estudos e sem internet o "
        "aluno fica atrasado.\n\n"
        "Também tem a questão da familia, que muitas vezes não tem dinheiro para comprar "
        "um computador.\n\n"
        "Por isso o governo deveria fazer alguma coisa para melhorar essa situação, pois "
        "todos merecem estudar.",
    ),
    (
        "Carla Mendes Rocha",
        "No filme da vida real de milhares de jovens brasileiros, a cena se repete: o "
        "trabalho é enviado pelo celular, mas os dados acabaram. A exclusão digital, "
        "muitas vezes invisível, aprofunda desigualdades que a escola deveria reduzir.\n\n"
        "Sob esse viés, a ausência de equipamentos é apenas parte do problema. Sem formação "
        "continuada, parte dos docentes não se sente segura para usar os recursos "
        "disponíveis, e o computador vira enfeite.\n\n"
        "Ademais, o acesso precário em casa faz com que a tarefa on-line premie quem já "
        "tem mais. Desse modo, a tecnologia, que poderia incluir, passa a selecionar.\n\n"
        "Logo, as secretarias de educação devem oferecer formação aos professores e "
        "emprestar equipamentos aos estudantes, por meio das bibliotecas escolares, para "
        "que a conexão se converta em aprendizagem.",
    ),
    (
        "Diego Ferreira Santos",
        "A inclusão digital nas escolas é um desafio para o Brasil. Isso acontece porque "
        "falta investimento e também falta planejamento.\n\n"
        "Primeiramente, o dinheiro que é destinado nem sempre chega onde precisa. Há "
        "escolas que receberam computadores porém não tinham rede elétrica adequada para "
        "ligar eles.\n\n"
        "Em segundo lugar, não existe manutenção. Quando um aparelho quebra, ele fica "
        "parado por meses, e a turma volta a usar apenas o quadro.\n\n"
        "Dessa forma, é necessário que as prefeituras contratem técnicos para cuidar dos "
        "equipamentos e que os conselhos escolares acompanhem o uso do orçamento, para "
        "garantir que o investimento realmente beneficie os estudantes.",
    ),
    (
        "Eduarda Nunes Almeida",
        "Segundo o artigo 206 da Constituição, o ensino deve oferecer igualdade de "
        "condições. Contudo essa igualdade ainda está distante quando se fala em "
        "tecnologia.\n\n"
        "Nas zonas rurais, por exemplo, o sinal de internet é fraco ou inexistente, e "
        "estudantes precisam andar até pontos altos para baixar uma atividade. Essa "
        "realidade revela que a política educacional não considera as diferenças entre as "
        "regiões.\n\n"
        "Outro ponto é o letramento digital: ter o aparelho não significa saber distinguir "
        "uma fonte confiável de um boato. A escola precisa ensinar isso.\n\n"
        "Assim, o governo federal deve priorizar a expansão da rede nas escolas do campo, "
        "e as escolas devem incluir a checagem de informações nas aulas, formando usuários "
        "críticos e autônomos.",
    ),
    (
        "Felipe Costa Barbosa",
        "A tecnologia mudou o mundo, porem a escola não acompanhou essa mudança. Muitos "
        "alunos só tem contato com computador quando vão em uma lan house.\n\n"
        "Acredito que o principal motivo é o descaso. Se houvesse interesse, as escolas "
        "teriam laboratórios abertos e professores preparados.\n\n"
        "Para resolver, o Estado deve investir em equipamentos e internet, pois sem isso "
        "os jovens de escola pública vão continuar em desvantagem no vestibular e no "
        "mercado de trabalho.",
    ),
]


class Command(BaseCommand):
    help = "Popula o banco de desenvolvimento: alunos, textos, atividade e redações."

    def add_arguments(self, parser):
        parser.add_argument("--professor", required=True, help="email do professor")
        parser.add_argument("--turma", help="nome da turma (dispensável se houver só uma)")

    def handle(self, *args, professor, turma, **opcoes):
        if not settings.DEBUG:
            raise CommandError("popular_dev só roda no ambiente de desenvolvimento (DEBUG).")
        professor = self._professor(professor)
        turma = self._turma(professor, turma)
        try:
            with transaction.atomic():
                self._popular(professor, turma)
        except contas.ErroDeRegra as erro:
            raise CommandError(erro.mensagem) from erro

    def _professor(self, email):
        professor = get_user_model().objects.filter(email=email.strip().lower()).first()
        if professor is None or not contas.e_professor_aprovado(professor):
            raise CommandError(f"Não há professor aprovado com o email {email}.")
        return professor

    def _turma(self, professor, nome):
        turmas = contas.turmas_ativas_do_professor(professor)
        if nome:
            turmas = turmas.filter(nome=nome)
        encontradas = list(turmas)
        if len(encontradas) != 1:
            raise CommandError(
                f"Esperava uma turma ativa do professor e achei {len(encontradas)}. "
                "Crie a turma ou indique o nome com --turma."
            )
        return encontradas[0]

    def _popular(self, professor, turma):
        alunos = [
            (self._aluno(professor, turma, nome, n), texto)
            for n, (nome, texto) in enumerate(ALUNOS, 1)
        ]
        atividade = self._atividade(professor, turma)
        enviadas = 0
        for aluno, texto in alunos:
            if aluno is None or Redacao.objects.filter(aluno=aluno, atividade=atividade).exists():
                continue
            redacoes.enviar(aluno, atividade, texto=texto)
            enviadas += 1
        self.stdout.write(f"Redações enviadas agora: {enviadas}.")
        for aluno, _texto in alunos:
            if aluno is not None:
                self.stdout.write(f"  {aluno.email}  ({aluno.nome})")
        self.stdout.write(self.style.SUCCESS(f"Senha das contas novas: {SENHA_DE_TESTE}"))

    def _aluno(self, professor, turma, nome, numero):
        """Conta de aluno aprovado na turma; None se a conta já existe fora dela."""
        Usuario = get_user_model()
        email = f"aluno{numero}.turma{turma.pk}@{DOMINIO}"
        aluno = Usuario.objects.filter(email=email).first()
        if aluno is None:
            aluno = Usuario.objects.create_user(
                email,
                SENHA_DE_TESTE,
                nome=nome,
                matricula=f"TESTE{turma.pk:03d}{numero:02d}",
                aceitou_termos_em=timezone.now(),
                versao_termos=contas.VERSAO_TERMOS,
            )
            EmailAddress.objects.create(user=aluno, email=email, verified=True, primary=True)
            contas.pedir_entrada(aluno, turma.codigo)
            contas.aprovar_entrada(professor, turma, aluno)
            aluno = Usuario.objects.get(pk=aluno.pk)
        if contas.turma_aprovada_id(aluno) != turma.pk:
            self.stdout.write(f"{email} não está mais na turma; deixei como está.")
            return None
        return aluno

    def _atividade(self, professor, turma):
        existente = (
            atividades.atividades_visiveis_para(professor).filter(tema=TEMA, turmas=turma).first()
        )
        if existente is not None:
            return existente
        textos = [
            atividades.criar_texto(professor, titulo=titulo, texto=texto)
            for titulo, texto in TEXTOS_MOTIVADORES
        ]
        agora = timezone.now()
        return atividades.criar_atividade(
            professor,
            tema=TEMA,
            inicio_em=agora,
            prazo_em=agora + timedelta(days=DIAS_DE_PRAZO),
            turmas=[turma],
            textos=textos,
        )
