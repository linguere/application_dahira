"""Traçabilité des modifications (UC2 « historique des changements », UC51).

Les modèles métier enregistrés via `suivre_modele` sont journalisés
automatiquement à chaque création, modification (avec le détail des champs
modifiés) et suppression.
"""

import logging

from django.db.models.signals import post_delete, post_save, pre_save

from .middleware import ip_courante, utilisateur_courant

logger = logging.getLogger(__name__)

CHAMPS_IGNORES = {"date_creation", "date_modification", "password", "last_login"}


def journaliser(action, objet=None, details="", utilisateur=None, ip=None):
    from .models import JournalAudit

    utilisateur = utilisateur or utilisateur_courant()
    try:
        JournalAudit.objects.create(
            utilisateur=utilisateur if utilisateur and utilisateur.pk else None,
            nom_utilisateur=getattr(utilisateur, "username", "") or "",
            action=action,
            type_objet=objet._meta.verbose_name if objet is not None else "",
            id_objet=str(objet.pk) if objet is not None and objet.pk is not None else "",
            representation=str(objet)[:255] if objet is not None else "",
            details=details,
            adresse_ip=ip or ip_courante(),
        )
    except Exception:  # le journal ne doit jamais bloquer l'opération métier
        logger.exception("Impossible d'écrire dans le journal d'audit")


def _valeurs(instance):
    valeurs = {}
    for champ in instance._meta.concrete_fields:
        if champ.name in CHAMPS_IGNORES:
            continue
        valeurs[champ.name] = (champ.verbose_name, getattr(instance, champ.attname))
    return valeurs


def _avant_sauvegarde(sender, instance, raw=False, **kwargs):
    if raw or instance.pk is None:
        instance._audit_anciennes_valeurs = None
        return
    try:
        ancien = sender._default_manager.get(pk=instance.pk)
    except sender.DoesNotExist:
        instance._audit_anciennes_valeurs = None
    else:
        instance._audit_anciennes_valeurs = _valeurs(ancien)


def _apres_sauvegarde(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    from .models import JournalAudit

    anciennes = getattr(instance, "_audit_anciennes_valeurs", None)
    if created or anciennes is None:
        journaliser(JournalAudit.Action.CREATION, instance)
        return
    nouvelles = _valeurs(instance)
    changements = []
    for nom, (libelle, valeur) in nouvelles.items():
        ancienne = anciennes.get(nom, (libelle, None))[1]
        if ancienne != valeur:
            changements.append(f"{libelle} : « {ancienne} » → « {valeur} »")
    if not changements:
        return
    action = JournalAudit.Action.MODIFICATION
    if "actif" in nouvelles and anciennes.get("actif", (None, None))[1] and not nouvelles["actif"][1]:
        action = JournalAudit.Action.DESACTIVATION
    journaliser(action, instance, "\n".join(changements))


def _apres_suppression(sender, instance, **kwargs):
    from .models import JournalAudit

    journaliser(JournalAudit.Action.SUPPRESSION, instance)


def suivre_modele(modele):
    uid = f"audit_{modele._meta.label}"
    pre_save.connect(_avant_sauvegarde, sender=modele, dispatch_uid=uid + "_pre")
    post_save.connect(_apres_sauvegarde, sender=modele, dispatch_uid=uid + "_post")
    post_delete.connect(_apres_suppression, sender=modele, dispatch_uid=uid + "_del")
