# ruff: noqa: E501
"""Frases do allauth que o projeto traduz por cima do catálogo dele (ADR 0025, 0027 e 0064):
as que vinham pela metade em inglês e as que usavam outros termos ("e-mail", "Cadastrar-se",
"autenticação de dois fatores").

Declarar o texto original aqui faz o `makemessages` levá-lo para o catálogo do projeto,
que vale sobre o do allauth. Este módulo não é importado por ninguém.
"""

from django.utils.translation import gettext_noop

gettext_noop("Already have an account? Then please %(link)ssign in%(end_link)s.")
gettext_noop("You cannot remove your primary email address.")
gettext_noop("This email address is already associated with this account.")
gettext_noop("The email address and/or password you specified are not correct.")
gettext_noop("A user is already registered with this email address.")
gettext_noop("You cannot add more than %d email addresses.")
gettext_noop("Too many failed login attempts. Try again later.")
gettext_noop("The email address is not assigned to any user account.")
gettext_noop("Your primary email address must be verified.")
gettext_noop("Email")
gettext_noop("Email address")
gettext_noop("Email (again)")
gettext_noop("Email address confirmation")
gettext_noop("Email (optional)")
gettext_noop("You must type the same email each time.")
gettext_noop(
    "You cannot add an email address to an account protected by two-factor authentication."
)
gettext_noop("You cannot deactivate two-factor authentication.")
gettext_noop("You cannot generate recovery codes without having two-factor authentication enabled.")
gettext_noop(
    "You cannot activate two-factor authentication until you have verified your email address."
)
gettext_noop("Email Verification")
gettext_noop("Enter Email Verification Code")
gettext_noop("Use a different email address")
gettext_noop("Email Addresses")
gettext_noop("The following email addresses are associated with your account:")
gettext_noop("Add Email Address")
gettext_noop("Add Email")
gettext_noop("Do you really want to remove the selected email address?")
gettext_noop(
    "You are receiving this email because you or someone else tried to signup for an\naccount using email address:\n\n%(email)s\n\nHowever, an account using that email address already exists.  In case you have\nforgotten about this, please use the password forgotten procedure to recover\nyour account:\n\n%(password_reset_url)s"
)
gettext_noop("You are receiving this mail because the following change was made to your account:")
gettext_noop("Your email has been changed from %(from_email)s to %(to_email)s.")
gettext_noop("Email Changed")
gettext_noop("Your email has been confirmed.")
gettext_noop("Email Confirmation")
gettext_noop(
    "You're receiving this email because user %(user_display)s has given your email address to register an account on %(site_domain)s."
)
gettext_noop(
    "Your email verification code is listed below. Please enter it in your open browser window."
)
gettext_noop("Please Confirm Your Email Address")
gettext_noop("Email address %(deleted_email)s has been removed from your account.")
gettext_noop("Email Removed")
gettext_noop("This mail can be safely ignored if you did not initiate this action.")
gettext_noop(
    "You're receiving this email because you or someone else has requested a password reset for your user account.\nIt can be safely ignored if you did not request a password reset. Click the link below to reset your password."
)
gettext_noop("Password Reset Email")
gettext_noop(
    "You are receiving this email because you, or someone else, tried to access an account with email %(email)s. However, we do not have any record of such an account in our database."
)
gettext_noop("Email Address")
gettext_noop("Current email")
gettext_noop("Your email address is still pending verification.")
gettext_noop("Change Email")
gettext_noop("Confirm Email Address")
gettext_noop(
    'Please confirm that <a href="mailto:%(email)s">%(email)s</a> is an email address for user %(user_display)s.'
)
gettext_noop(
    'This email confirmation link expired or is invalid. Please <a href="%(email_url)s">issue a new email confirmation request</a>.'
)
gettext_noop("You cannot remove your primary email address (%(email)s).")
gettext_noop("Confirmation email sent to %(email)s.")
gettext_noop("Removed email address %(email)s.")
gettext_noop("Primary email address set.")
gettext_noop(
    "Forgotten your password? Enter your email address below, and we'll send you an email allowing you to reset it."
)
gettext_noop(
    "We have sent you an email. If you have not received it please check your spam folder. Otherwise contact us if you do not receive it in a few minutes."
)
gettext_noop("Signup")
gettext_noop("Sign Up")
gettext_noop(
    "You currently do not have any email address set up. You should really add an email address so you can receive notifications, reset your password, etc."
)
gettext_noop("Verify Your Email Address")
gettext_noop(
    "We have sent an email to you for verification. Follow the link provided to finalize the signup process. If you do not see the verification email in your main inbox, check your spam folder. Please contact us if you do not receive the verification email within a few minutes."
)
gettext_noop(
    "This part of the site requires us to verify that\nyou are who you claim to be. For this purpose, we require that you\nverify ownership of your email address. "
)
gettext_noop(
    "We have sent an email to you for\nverification. Please click on the link inside that email. If you do not see the verification email in your main inbox, check your spam folder. Otherwise\ncontact us if you do not receive it within a few minutes."
)
gettext_noop(
    '<strong>Note:</strong> you can still <a href="%(email_url)s">change your email address</a>.'
)
gettext_noop("Two-Factor Authentication")
gettext_noop(
    "Your account is protected by two-factor authentication. Please enter an authenticator code:"
)
gettext_noop("A new set of Two-Factor Authentication recovery codes has been generated.")
gettext_noop(
    "To protect your account with two-factor authentication, scan the QR code below with your authenticator app. Then, input the verification code generated by the app below."
)
