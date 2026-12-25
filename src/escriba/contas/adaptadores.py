"""Adaptadores do django-allauth (ADR 0017)."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.mfa.adapter import DefaultMFAAdapter
from allauth.mfa.models import Authenticator
from django import forms
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from . import politicas, servicos
from .bloqueio import mensagem_de_bloqueio
from .models import Perfil
from .servicos import VERSAO_TERMOS


class AdaptadorDeConta(DefaultAccountAdapter):
    def clean_email(self, email):
        """O domínio das contas excluídas é reservado (ADR 0066)."""
        email = super().clean_email(email)
        if email.strip().lower().endswith(f"@{servicos.DOMINIO_ANONIMO}"):
            raise forms.ValidationError(_("Use outro email."), code="email_reservado")
        return email

    def send_confirmation_mail(self, request, emailconfirmation, signup: bool) -> None:
        """Cadastro com matrícula em uso não recebe o link de confirmação, e sim a
        explicação (ADR 0068). Todo o resto segue igual a um cadastro aceito."""
        endereco = emailconfirmation.email_address
        if servicos.cadastro_sem_matricula(endereco.user):
            servicos.avisar_matricula_em_uso(endereco.user)
            return
        super().send_confirmation_mail(request, emailconfirmation, signup)

    def get_login_redirect_url(self, request):
        """Depois do login, a página de atividades do perfil (RF04). Quem ainda não tem
        atividades para ver (administrador, professor pendente, aluno sem turma
        aprovada) vai para o painel."""
        user = request.user
        if politicas.e_professor_aprovado(user):
            return reverse("atividades:atividade_lista")
        if servicos.turmas_aprovadas_ids(user).exists():
            return reverse("redacoes:minhas_atividades")
        return super().get_login_redirect_url(request)

    def pre_login(self, request, user, **kwargs):
        """Conta suspensa ou encerrada nem começa a sessão (ADR 0061)."""
        if bloqueio := servicos.bloqueio_vigente(user):
            messages.error(request, mensagem_de_bloqueio(bloqueio))
            return redirect("account_login")
        return super().pre_login(request, user, **kwargs)

    def save_user(self, request, user, form, commit=True):
        """Grava os campos do cadastro. Professor nasce pendente: só entra depois que
        o administrador aprova (RN15). O aceite dos termos guarda a versão (ADR 0018)."""
        user = super().save_user(request, user, form, commit=False)
        dados = form.cleaned_data
        user.nome = dados["nome"]
        user.perfil = dados["perfil"]
        user.matricula = None if form.matricula_em_uso else dados["matricula"]
        user.aceitou_termos_em = timezone.now()
        user.versao_termos = VERSAO_TERMOS
        if commit:
            user.save()
            if user.perfil == Perfil.PROFESSOR and user.matricula:
                servicos.avisar_professor_pendente(user)
        return user


class AdaptadorDeMFA(DefaultMFAAdapter):
    def can_delete_authenticator(self, authenticator: Authenticator) -> bool:
        """Professor e administrador não desligam o TOTP: o MFA é obrigatório (ADR 0017)."""
        perfis = (Perfil.PROFESSOR, Perfil.ADMINISTRADOR)
        exigido = getattr(settings, "MFA_OBRIGATORIO", True)
        obrigatorio = exigido and authenticator.user.perfil in perfis
        if obrigatorio and authenticator.type == Authenticator.Type.TOTP:
            return False
        return super().can_delete_authenticator(authenticator)
