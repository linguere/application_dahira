from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .audit import journaliser
from .middleware import ip_de_la_requete
from .models import JournalAudit


@receiver(user_logged_in)
def connexion(sender, request, user, **kwargs):
    journaliser(JournalAudit.Action.CONNEXION, user, utilisateur=user, ip=ip_de_la_requete(request))


@receiver(user_logged_out)
def deconnexion(sender, request, user, **kwargs):
    if user is not None:
        journaliser(JournalAudit.Action.DECONNEXION, user, utilisateur=user, ip=ip_de_la_requete(request))


@receiver(user_login_failed)
def echec_connexion(sender, credentials, request=None, **kwargs):
    journaliser(
        JournalAudit.Action.ECHEC_CONNEXION,
        details=f"Identifiant saisi : {credentials.get('username', '')}",
        ip=ip_de_la_requete(request) if request is not None else None,
    )
