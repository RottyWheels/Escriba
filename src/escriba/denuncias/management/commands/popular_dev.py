"""Dados de exemplo para testar à mão no ambiente de desenvolvimento.

    docker compose exec web python manage.py popular_dev \
        --professor prof@teste.local --turma 1814

Cria alunos aprovados na turma e duas atividades, cada uma com uma redação por aluno:
uma em andamento e uma com o prazo já encerrado, em que há correções publicadas, uma em
rascunho e redações por corrigir. Passa pelos serviços dos módulos, então as regras e a
auditoria valem como na tela; a atividade encerrada é criada com o relógio recuado
(ADR 0038). Pode rodar de novo: o que já existe é mantido. Só roda com DEBUG ligado.

Para um ambiente de teste online (sem DEBUG), como o da Vercel, há opções extras:
`--permitir-sem-debug` libera o comando, `--aprovar-professor` aprova um professor
pendente, `--criar-turma NOME` cria a turma se o professor ainda não tiver essa e
`--senha` define a senha das contas de aluno, inclusive das que já existem. Sem DEBUG,
`--senha` é obrigatória e não pode ser a padrão, que está neste arquivo (ADR 0067).
Nunca use em produção.
Fica em `denuncias`, a camada acima de `correcao`, porque usa atividades e correção e
`correcao` não importa `atividades` (ADR 0011, 0018 e 0038).
"""

from datetime import timedelta
from unittest import mock

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from escriba.atividades import servicos as atividades
from escriba.contas import servicos as contas
from escriba.correcao import servicos as correcao
from escriba.redacoes import servicos as redacoes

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

# Atividade com o prazo já encerrado, para haver o que corrigir e o que ver corrigido.
TEMA_ENCERRADO = "O papel das bibliotecas públicas na formação de leitores no Brasil"
ABERTA_HA_DIAS = 21

TEXTOS_MOTIVADORES_ENCERRADA = [
    (
        "Texto I: o livro perto de casa",
        "Para muitos brasileiros, a biblioteca pública ou escolar é o único lugar onde é "
        "possível ler sem pagar. Quando ela fecha, abre em horário de trabalho ou fica "
        "longe do bairro, o direito de ler passa a depender da renda.",
    ),
    (
        "Texto II: mais que estantes",
        "Uma biblioteca viva tem acervo renovado, mediadores de leitura, clubes, oficinas "
        "e espaço para estudar. O prédio com livros trancados conserva o acervo, mas não "
        "forma leitores.",
    ),
]

# Na ordem de ALUNOS.
REDACOES_ENCERRADA = [
    "A biblioteca pública é uma das poucas portas de entrada gratuitas para a leitura. "
    "No entanto, o abandono desses espaços afasta os jovens dos livros.\n\n"
    "Em primeiro lugar, o acervo desatualizado desestimula o leitor, que não encontra "
    "autores do seu tempo. Além disso, a falta de mediadores faz com que o estudante "
    "entre, olhe as estantes e saia sem saber por onde começar.\n\n"
    "Portanto, cabe às prefeituras renovar os acervos e contratar mediadores de leitura, "
    "por meio de editais anuais, a fim de formar leitores autônomos.",
    "A leitura é importante e a leitura abre portas, mais muita gente não tem onde "
    "ler.\n\n"
    "Na minha cidade a bibilioteca fecha as cinco horas e quem trabalha não consegue ir. "
    "Os livro que tem lá são antigos.\n\n"
    "Por isso alguma coisa precisa ser feita para resolver esse problema.",
    "Em cidades onde o livro custa o equivalente a um dia de trabalho, a biblioteca "
    "pública deixa de ser serviço cultural e se torna política de igualdade.\n\n"
    "Sob essa ótica, o horário comercial de funcionamento exclui o trabalhador e o "
    "estudante do noturno. Ademais, a concentração das unidades no centro impõe ao morador "
    "da periferia o custo do transporte.\n\n"
    "Logo, as secretarias de cultura devem ampliar o horário e criar pontos de leitura "
    "nos bairros, em parceria com as escolas, para que o acesso ao livro não dependa do "
    "endereço.",
    "As bibliotecas públicas tem um papel central na formação de leitores, porém são "
    "pouco lembradas no orçamento.\n\n"
    "Isso se vê nos prédios sem manutenção e nos acervos formados só por doações. Sem "
    "verba fixa, cada gestão recomeça do zero.\n\n"
    "Assim, é necessário que os municípios reservem uma parcela do orçamento da cultura "
    "para as bibliotecas e publiquem como ela foi gasta.",
    "Antonio Candido defendia a literatura como um direito humano. Se ler é um direito, "
    "a biblioteca pública é uma das formas de o Estado garanti-lo.\n\n"
    "Contudo, esse direito esbarra na ausência de bibliotecas em funcionamento em muitos "
    "municípios e na imagem da leitura como obrigação escolar.\n\n"
    "Desse modo, o Ministério da Cultura deve financiar clubes de leitura nas bibliotecas "
    "municipais, para aproximar os jovens do livro pelo prazer e pela conversa.",
    "Hoje os jovens preferem o celular do que o livro, e a biblioteca ficou "
    "esquecida.\n\n"
    "Acredito que se a biblioteca tivesse wifi, computadores e eventos, mais pessoas iam "
    "frequentar ela.\n\n"
    "Para resolver, o governo deve modernizar esses espaços e divulgar o que eles "
    "oferecem.",
]

# Por índice do aluno. Quem não aparece aqui fica sem correção, para o professor testar.
# Marcadores: (tipo, trecho do texto, comentário).
CORRECOES = {
    0: {
        "notas": [200, 160, 160, 200, 160],
        "comentario": "Texto bem organizado e com proposta clara. Para subir, traga um "
        "repertório de fora dos textos motivadores.",
        "marcadores": [
            ("argumentacao", "o abandono desses espaços", "Que dado ou exemplo mostra isso?"),
            ("estrutura", "Além disso", "Este argumento merece um parágrafo só dele."),
        ],
        "publicar": True,
    },
    1: {
        "notas": [80, 120, 80, 80, 40],
        "comentario": "Você parte de uma experiência real, e isso é bom. Revise a "
        "concordância e detalhe a proposta: quem faz, o que faz, como e para quê.",
        "marcadores": [
            ("repeticao", "leitura", "Procure um sinônimo ou reescreva a frase."),
            ("gramatica", "mais muita", "Aqui o sentido é de oposição: “mas”."),
            ("ortografia", "bibilioteca", "Biblioteca."),
            ("gramatica", "Os livro", "Concordância: “os livros”."),
            ("argumentacao", "alguma coisa precisa ser feita", "Proposta vaga. O quê, e por quem?"),
        ],
        "publicar": True,
    },
    2: {
        "notas": [200, 200, 160, 200, 200],
        "comentario": "Ótima redação. A tese aparece cedo e a conclusão responde aos dois "
        "argumentos.",
        "marcadores": [
            ("argumentacao", "política de igualdade", "Boa tese."),
        ],
        "publicar": True,
    },
    3: {
        "notas": [160, 120, None, None, None],
        "comentario": "",
        "marcadores": [
            ("gramatica", "tem um papel", "Plural: “têm”."),
        ],
        "publicar": False,
    },
}


class Command(BaseCommand):
    help = "Popula o banco de desenvolvimento: alunos, atividades, redações e correções."

    def add_arguments(self, parser):
        parser.add_argument("--professor", required=True, help="email do professor")
        parser.add_argument("--turma", help="nome da turma (dispensável se houver só uma)")
        parser.add_argument(
            "--permitir-sem-debug",
            action="store_true",
            help="libera o comando fora do DEBUG (só para o ambiente de teste online)",
        )
        parser.add_argument(
            "--aprovar-professor",
            action="store_true",
            help="aprova o professor se ele ainda estiver aguardando aprovação",
        )
        parser.add_argument(
            "--criar-turma",
            action="store_true",
            help="cria a turma (nome em --turma) se o professor ainda não a tiver",
        )
        parser.add_argument("--senha", help="senha das contas de aluno (obrigatória fora do DEBUG)")

    def handle(
        self,
        *args,
        professor,
        turma,
        permitir_sem_debug=False,
        aprovar_professor=False,
        criar_turma=False,
        senha=None,
        **opcoes,
    ):
        if not settings.DEBUG and not permitir_sem_debug:
            raise CommandError("popular_dev só roda no ambiente de desenvolvimento (DEBUG).")
        if not settings.DEBUG:
            self._exigir_senha_propria(senha)
        self.trocar_senha = senha is not None
        self.senha = senha or SENHA_DE_TESTE
        professor = self._professor(professor, aprovar_professor)
        if criar_turma:
            turma = self._criar_turma(professor, turma)
        turma = self._turma(professor, turma)
        try:
            with transaction.atomic():
                self._popular(professor, turma)
        except contas.ErroDeRegra as erro:
            raise CommandError(erro.mensagem) from erro

    def _exigir_senha_propria(self, senha):
        if not senha or senha == SENHA_DE_TESTE:
            raise CommandError(
                "Fora do DEBUG, informe --senha com uma senha só sua: a padrão está no "
                "repositório, que é público."
            )
        try:
            validate_password(senha)
        except ValidationError as erro:
            raise CommandError(" ".join(erro.messages)) from erro

    def _professor(self, email, aprovar=False):
        professor = get_user_model().objects.filter(email=email.strip().lower()).first()
        if aprovar and professor is not None:
            contas.aprovar_professor_de_teste(professor)
        if professor is None or not contas.e_professor_aprovado(professor):
            raise CommandError(f"Não há professor aprovado com o email {email}.")
        return professor

    def _criar_turma(self, professor, nome):
        if not nome:
            raise CommandError("--criar-turma precisa do nome da turma em --turma.")
        contas.criar_turma_de_teste(professor, nome)
        return nome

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
        agora = timezone.now()
        atividade = self._atividade(
            professor, turma, atividades.Categoria.TECNOLOGIA, TEMA, TEXTOS_MOTIVADORES, agora
        )
        enviadas = sum(self._enviar(aluno, atividade, texto) is not None for aluno, texto in alunos)

        # Os serviços só aceitam envio antes do prazo e correção depois dele. Para ter as
        # duas coisas, a atividade e os envios acontecem com o relógio no passado.
        passado = agora - timedelta(days=ABERTA_HA_DIAS)
        with mock.patch("django.utils.timezone.now", return_value=passado):
            encerrada = self._atividade(
                professor,
                turma,
                atividades.Categoria.EDUCACAO,
                TEMA_ENCERRADO,
                TEXTOS_MOTIVADORES_ENCERRADA,
                passado,
            )
            novas = [
                self._enviar(aluno, encerrada, texto)
                for (aluno, _texto), texto in zip(alunos, REDACOES_ENCERRADA, strict=True)
            ]
        tipos = correcao.tipos_de_marcador()
        corrigidas = 0
        for indice, redacao in enumerate(novas):
            if redacao is not None and indice in CORRECOES:
                self._corrigir(professor, redacao, tipos, **CORRECOES[indice])
                corrigidas += CORRECOES[indice]["publicar"]
        enviadas += sum(redacao is not None for redacao in novas)
        self.stdout.write(f"Redações enviadas agora: {enviadas}.")
        self.stdout.write(f"Correções publicadas agora: {corrigidas}.")
        for aluno, _texto in alunos:
            if aluno is not None:
                self.stdout.write(f"  {aluno.email}  ({aluno.nome})")
        if settings.DEBUG:
            self.stdout.write(self.style.SUCCESS(f"Senha das contas de aluno: {self.senha}"))

    def _enviar(self, aluno, atividade, texto):
        """A redação enviada agora; None se o aluno saiu da turma ou já tinha enviado."""
        if aluno is None:
            return None
        if redacoes.redacoes_visiveis_para(aluno).filter(atividade=atividade).exists():
            return None
        return redacoes.enviar(aluno, atividade, texto=texto)

    def _corrigir(self, professor, redacao, tipos, *, notas, comentario, marcadores, publicar):
        for codigo, trecho, nota_do_trecho in marcadores:
            inicio = redacao.texto.index(trecho)
            correcao.marcar_trecho(
                professor,
                redacao,
                tipo=tipos[codigo],
                inicio=inicio,
                fim=inicio + len(trecho),
                comentario=nota_do_trecho,
            )
        correcao.salvar_notas(
            professor,
            redacao,
            notas=dict(zip(correcao.COMPETENCIAS, notas, strict=True)),
            comentario=comentario,
        )
        if publicar:
            correcao.concluir(professor, redacao)

    def _aluno(self, professor, turma, nome, numero):
        """Conta de aluno aprovado na turma; None se a conta já existe fora dela."""
        Usuario = get_user_model()
        email = f"aluno{numero}.turma{turma.pk}@{DOMINIO}"
        aluno = Usuario.objects.filter(email=email).first()
        if aluno is None:
            aluno = Usuario.objects.create_user(
                email,
                self.senha,
                nome=nome,
                matricula=f"TESTE{turma.pk:03d}{numero:02d}",
                aceitou_termos_em=timezone.now(),
                versao_termos=contas.VERSAO_TERMOS,
            )
            EmailAddress.objects.create(user=aluno, email=email, verified=True, primary=True)
            contas.pedir_entrada(aluno, turma.codigo)
            contas.aprovar_entrada(professor, turma, aluno)
            aluno = Usuario.objects.get(pk=aluno.pk)
        if turma.pk not in contas.turmas_aprovadas_ids(aluno):
            self.stdout.write(f"{email} não está mais na turma; deixei como está.")
            return None
        if self.trocar_senha and not aluno.check_password(self.senha):
            aluno.set_password(self.senha)
            aluno.save(update_fields=["password", "atualizado_em"])
        return aluno

    def _atividade(self, professor, turma, categoria, tema, textos_motivadores, inicio):
        existente = (
            atividades.atividades_visiveis_para(professor).filter(tema=tema, turmas=turma).first()
        )
        if existente is not None:
            return existente
        return atividades.criar_atividade(
            professor,
            categoria=categoria,
            tema=tema,
            inicio_em=inicio,
            prazo_em=inicio + timedelta(days=DIAS_DE_PRAZO),
            turmas=[turma],
            textos=[
                atividades.DadosDeTexto(titulo=titulo, texto=texto)
                for titulo, texto in textos_motivadores
            ],
        )
