from django.core.management.base import BaseCommand

from comptes.audit import journaliser
from comptes.models import JournalAudit
from comptes.sauvegardes import creer_sauvegarde, lister_sauvegardes


class Command(BaseCommand):
    help = "Crée une sauvegarde JSON des données (UC53). À planifier via cron pour l'automatiser."

    def add_arguments(self, parser):
        parser.add_argument("--conserver", type=int, default=30,
                            help="Nombre de sauvegardes à conserver (les plus anciennes sont supprimées).")

    def handle(self, *args, conserver, **options):
        chemin = creer_sauvegarde()
        journaliser(JournalAudit.Action.SAUVEGARDE, details=f"Sauvegarde automatique : {chemin.name}")
        for ancienne in lister_sauvegardes()[conserver:]:
            ancienne.unlink()
        self.stdout.write(self.style.SUCCESS(f"Sauvegarde créée : {chemin}"))
