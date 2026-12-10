from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from comptes.models import JournalAudit
from daara import services
from daara.models import AffectationEleveOustaz, Eleve, MemorisationCoran, Recompense
from statistiques.services import Statistiques
from talibes.models import StatutDahira, Talibe

from .base import DonneesDeBase


class TalibeTests(DonneesDeBase):
    def test_identifiant_genere_sequentiel(self):
        annee = timezone.localdate().year
        t1 = Talibe.objects.create(prenom="Awa", nom="Sow")
        t2 = Talibe.objects.create(prenom="Fatou", nom="Ba")
        self.assertEqual(t1.identifiant_unique, f"TLB{annee}001")
        self.assertEqual(t2.identifiant_unique, f"TLB{annee}002")
        self.assertTrue(t1.actif)
        self.assertEqual(t1.statut, StatutDahira.MEMBRE)

    def test_modifier_statut_et_desactivation_logique(self):
        t = Talibe.objects.create(prenom="Awa", nom="Sow")
        t.modifier_statut(StatutDahira.MOUKHADAM)
        t.desactiver()
        t.refresh_from_db()
        self.assertEqual(t.statut, StatutDahira.MOUKHADAM)
        self.assertFalse(t.est_actif())
        self.assertTrue(Talibe.objects.filter(pk=t.pk).exists())

    def test_historique_des_modifications(self):
        t = Talibe.objects.create(prenom="Awa", nom="Sow")
        t.mettre_a_jour({"telephone": "771112233"})
        entree = JournalAudit.objects.filter(id_objet=t.pk, action=JournalAudit.Action.MODIFICATION).first()
        self.assertIsNotNone(entree)
        self.assertIn("771112233", entree.details)


class EleveTests(DonneesDeBase):
    def test_code_et_historique_initial(self):
        self.assertTrue(self.eleve.code_personnel.startswith("ELV"))
        self.assertEqual(self.eleve.historique_niveaux.count(), 1)
        self.assertEqual(self.eleve.obtenir_oustaz_actuel(), self.oustaz1)

    def test_age_minimum_5_ans(self):
        e = Eleve(prenom="Petit", nom="Enfant", date_naissance=date(2022, 1, 1),
                  contact_tuteur="77", date_inscription=date(2025, 1, 1), niveau=self.n1)
        with self.assertRaises(ValidationError):
            e.full_clean()

    def test_naissance_avant_inscription_contrainte_bd(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Eleve.objects.create(prenom="X", nom="Y", date_naissance=date(2025, 1, 2),
                                 contact_tuteur="77", date_inscription=date(2025, 1, 1), niveau=self.n1)

    def test_changer_niveau_conserve_historique(self):
        services.changer_niveau(self.eleve, self.n2, date(2024, 6, 1))
        self.eleve.refresh_from_db()
        self.assertEqual(self.eleve.niveau, self.n2)
        self.assertEqual(self.eleve.historique_niveaux.count(), 2)
        self.assertEqual(self.n1.obtenir_niveau_suivant(), self.n2)
        self.assertEqual(self.n2.obtenir_niveau_precedent(), self.n1)


class AffectationTests(DonneesDeBase):
    def test_nouvelle_affectation_cloture_ancienne(self):
        services.affecter_eleve_oustaz(self.eleve, self.oustaz2, date(2024, 9, 1))
        actives = AffectationEleveOustaz.objects.filter(eleve=self.eleve, actif=True)
        self.assertEqual(actives.count(), 1)
        self.assertEqual(actives.get().oustaz, self.oustaz2)
        ancienne = AffectationEleveOustaz.objects.get(eleve=self.eleve, oustaz=self.oustaz1)
        self.assertFalse(ancienne.actif)
        self.assertEqual(ancienne.date_fin, date(2024, 9, 1))

    def test_unicite_affectation_active_en_base(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            AffectationEleveOustaz.objects.create(eleve=self.eleve, oustaz=self.oustaz2,
                                                  date_debut=date(2024, 3, 1))

    def test_oustaz_inactif_refuse(self):
        services.affecter_eleve_oustaz(self.eleve, self.oustaz2, date(2024, 9, 1))
        self.oustaz1.desactiver(date(2024, 10, 1))
        with self.assertRaises(ValidationError):
            services.affecter_eleve_oustaz(self.eleve, self.oustaz1, date(2024, 11, 1))

    def test_desactivation_oustaz_avec_eleves_refusee(self):
        with self.assertRaises(ValidationError):
            self.oustaz1.desactiver()

    def test_date_debut_avant_inscription_refusee(self):
        with self.assertRaises(ValidationError):
            services.affecter_eleve_oustaz(self.eleve, self.oustaz2, date(2023, 1, 1))

    def test_date_fin_apres_date_debut(self):
        aff = self.eleve.obtenir_affectation_active()
        with self.assertRaises(ValidationError):
            aff.terminer(aff.date_debut)


class MemorisationTests(DonneesDeBase):
    def test_memorisation_met_a_jour_eleve_et_recompense(self):
        m = services.enregistrer_memorisation(
            self.eleve, date(2025, 6, 1), validee_par=self.oustaz1, creer_recompense=True, mention="Très bien"
        )
        self.eleve.refresh_from_db()
        self.assertTrue(self.eleve.coran_memorise)
        self.assertEqual(self.eleve.date_memorisation_coran, date(2025, 6, 1))
        self.assertTrue(m.est_validee)
        self.assertEqual(m.obtenir_recompenses().count(), 1)
        self.assertEqual(Statistiques().total_hafiz, 1)

    def test_une_seule_memorisation_par_eleve(self):
        services.enregistrer_memorisation(self.eleve, date(2025, 6, 1))
        with self.assertRaises(ValidationError):
            services.enregistrer_memorisation(self.eleve, date(2025, 7, 1))

    def test_memorisation_avant_inscription_refusee(self):
        with self.assertRaises(ValidationError):
            services.enregistrer_memorisation(self.eleve, date(2023, 6, 1))

    def test_suppression_eleve_en_cascade(self):
        m = services.enregistrer_memorisation(self.eleve, date(2025, 6, 1), creer_recompense=True)
        self.eleve.delete()
        self.assertFalse(MemorisationCoran.objects.filter(pk=m.pk).exists())
        self.assertFalse(Recompense.objects.exists())
        self.assertFalse(AffectationEleveOustaz.objects.exists())

    def test_niveau_protege(self):
        from django.db.models import ProtectedError

        with self.assertRaises(ProtectedError):
            self.n1.delete()


class StatistiquesTests(DonneesDeBase):
    def test_indicateurs(self):
        Talibe.objects.create(prenom="A", nom="B", statut=StatutDahira.LAZIM)
        s = Statistiques()
        self.assertEqual(s.total_talibes, 1)
        self.assertEqual(s.total_eleves, 1)
        self.assertEqual(s.total_oustaz, 2)
        self.assertIn(("Lazim", 1), s.repartition_par_statut)
        self.assertEqual(s.obtenir_charge_oustaz()[0].nb_eleves, 1)
        rapport = Statistiques(date(2024, 1, 1), date(2024, 1, 31)).generer_rapport()
        self.assertEqual(rapport["nouveaux_eleves"].count(), 1)
        self.assertEqual(Statistiques(date.today() + timedelta(days=1)).generer_rapport()["nouveaux_eleves"].count(), 0)
