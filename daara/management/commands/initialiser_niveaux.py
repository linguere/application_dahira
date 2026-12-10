from django.core.management.base import BaseCommand

from daara.models import NiveauEtude

NIVEAUX = [
    ("N1", 1, "Alphabet arabe", "Apprentissage de l'alphabet arabe et phonétique"),
    ("N2", 2, "Juz Amma", "Lecture basique - Juz Amma (30ème partie du Coran)"),
    ("N3", 3, "Sourates courtes", "Lecture courante - Sourates courtes"),
    ("N4", 4, "Hizbs - étape 1", "Mémorisation progressive des Hizbs"),
    ("N5", 5, "Hizbs - étape 2", "Mémorisation progressive des Hizbs"),
    ("N6", 6, "Hizbs - étape 3", "Mémorisation progressive des Hizbs"),
    ("N7", 7, "Hizbs - étape 4", "Mémorisation progressive des Hizbs"),
    ("N8", 8, "Hafiz", "Achèvement complet (Hafiz)"),
]


class Command(BaseCommand):
    help = "Crée les niveaux d'étude d'exemple du diagramme de classes (§6) s'ils n'existent pas."

    def handle(self, *args, **options):
        crees = 0
        for code, ordre, libelle, description in NIVEAUX:
            if NiveauEtude.objects.filter(pk=code).exists() or NiveauEtude.objects.filter(ordre=ordre).exists():
                continue
            NiveauEtude.objects.create(code_niveau=code, ordre=ordre, libelle=libelle, description=description)
            crees += 1
        self.stdout.write(self.style.SUCCESS(f"{crees} niveau(x) créé(s)."))
