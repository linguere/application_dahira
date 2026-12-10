from datetime import date

from django.test import TestCase

from comptes.models import Role, Utilisateur
from daara import services
from daara.models import Eleve, NiveauEtude, Oustaz

MDP = "MotDePasse-Test-2025"


class DonneesDeBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.n1 = NiveauEtude.objects.create(code_niveau="N1", libelle="Alphabet", ordre=1)
        cls.n2 = NiveauEtude.objects.create(code_niveau="N2", libelle="Juz Amma", ordre=2)
        cls.n3 = NiveauEtude.objects.create(code_niveau="N3", libelle="Sourates", ordre=3)
        cls.oustaz1 = Oustaz.objects.create(prenom="Moustapha", nom="Diop", date_debut=date(2020, 1, 1))
        cls.oustaz2 = Oustaz.objects.create(prenom="Ibrahima", nom="Fall", date_debut=date(2020, 1, 1))
        cls.eleve = services.inscrire_eleve(
            Eleve(prenom="Modou", nom="Ndiaye", date_naissance=date(2014, 5, 10),
                  contact_tuteur="770000000", date_inscription=date(2024, 1, 15), niveau=cls.n1),
            oustaz=cls.oustaz1,
        )
        cls.admin = Utilisateur.objects.create_user("admin", password=MDP, role=Role.ADMINISTRATEUR)
        cls.secretaire = Utilisateur.objects.create_user("secretaire", password=MDP, role=Role.SECRETAIRE)
        cls.consultant = Utilisateur.objects.create_user("consultant", password=MDP, role=Role.CONSULTANT)
        cls.user_oustaz = Utilisateur.objects.create_user(
            "oustaz", password=MDP, role=Role.OUSTAZ, oustaz=cls.oustaz1
        )
        cls.user_oustaz2 = Utilisateur.objects.create_user(
            "oustaz2", password=MDP, role=Role.OUSTAZ, oustaz=cls.oustaz2
        )
