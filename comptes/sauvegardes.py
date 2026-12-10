"""UC53 / UC54 : sauvegarde et restauration des données de l'application.

Les sauvegardes sont des exports JSON (`dumpdata`) des données métier,
indépendants du moteur (MySQL ou autre). Pour une sauvegarde binaire complète
du serveur MySQL, utilisez en complément `mysqldump` (voir README).
"""

import re
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

APPLICATIONS_SAUVEGARDEES = ["auth.group", "comptes", "talibes", "daara"]
MOTIF_NOM = re.compile(r"^sauvegarde-\d{8}-\d{6}\.json$")


def dossier():
    chemin = Path(settings.SAUVEGARDES_DIR)
    chemin.mkdir(parents=True, exist_ok=True)
    return chemin


def creer_sauvegarde():
    nom = f"sauvegarde-{timezone.localtime():%Y%m%d-%H%M%S}.json"
    chemin = dossier() / nom
    with open(chemin, "w", encoding="utf-8") as f:
        call_command(
            "dumpdata", *APPLICATIONS_SAUVEGARDEES, natural_foreign=True, indent=1, stdout=f,
        )
    return chemin


def lister_sauvegardes():
    return sorted(
        (p for p in dossier().glob("sauvegarde-*.json") if MOTIF_NOM.match(p.name)),
        key=lambda p: p.name,
        reverse=True,
    )


def chemin_sauvegarde(nom):
    """Retourne le chemin d'une sauvegarde existante (nom validé, pas de traversée)."""
    if not MOTIF_NOM.match(nom):
        return None
    chemin = dossier() / nom
    return chemin if chemin.is_file() else None


@transaction.atomic
def restaurer(chemin):
    sortie = StringIO()
    call_command("loaddata", str(chemin), stdout=sortie)
    return sortie.getvalue().strip()
